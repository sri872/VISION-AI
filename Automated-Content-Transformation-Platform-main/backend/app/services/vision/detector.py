import logging
import os
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import torch

from app.core.config import get_settings

logger = logging.getLogger("actp.vision.detector")

CANONICAL_CLASSES = [
    "motorcycle",
    "rider",
    "helmet",
    "no_helmet",
    "number_plate",
]

CLASS_ALIASES = {
    "motorcycle": "motorcycle",
    "motorbike": "motorcycle",
    "bike": "motorcycle",
    "rider": "rider",
    "person": "rider",
    "helmet": "helmet",
    "with helmet": "helmet",
    "with_helmet": "helmet",
    "no_helmet": "no_helmet",
    "without helmet": "no_helmet",
    "without_helmet": "no_helmet",
    "no helmet": "no_helmet",
    "face": "no_helmet",
    "number_plate": "number_plate",
    "number plate": "number_plate",
    "license_plate": "number_plate",
    "plate": "number_plate",
}

CHAINED_MODEL_FILES = {
    "coco": "yolo11n.pt",
    "helmet": "helmet-11s.pt",
    "plate": "license-plate-finetune-v1n.pt",
}


def canonicalize_class_name(raw_name: str) -> str:
    cleaned = raw_name.strip().lower().replace("-", "_")
    return CLASS_ALIASES.get(cleaned, cleaned)


def _person_near_motorcycle(person_box: List[float], moto_boxes: List[List[float]]) -> bool:
    """Checks if a COCO person box overlaps or sits on a detected motorcycle."""
    px1, py1, px2, py2 = person_box
    pw = max(1.0, px2 - px1)
    for mx1, my1, mx2, my2 in moto_boxes:
        mw = max(1.0, mx2 - mx1)
        mh = max(1.0, my2 - my1)
        ix1, iy1 = max(px1, mx1), max(py1, my1)
        ix2, iy2 = min(px2, mx2), min(py2, my2)
        inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        area_p = pw * max(1.0, py2 - py1)
        area_m = mw * mh
        union = area_p + area_m - inter
        iou = inter / union if union > 0 else 0.0
        horiz_overlap = max(0.0, min(px2, mx2) - max(px1, mx1))
        overlap_ratio = horiz_overlap / min(pw, mw)
        vert_gap = max(0.0, max(py1 - my2, my1 - py2))
        if iou >= 0.01 or (overlap_ratio >= 0.20 and vert_gap <= 0.6 * mh):
            return True
    return False


class VisionDetector:
    """
    Supports:
    1) A single custom 5-class YOLO11s checkpoint (VISION_MODEL_PATH), OR
    2) A 3-stage chained genuine YOLO11 pipeline (yolo11n.pt + helmet-11s.pt + license-plate-finetune-v1n.pt)
       in VISION_CHAINED_MODELS_DIR.
    Gracefully reports MODEL_NOT_CONFIGURED / UNSUPPORTED_MODEL / MODEL_LOAD_FAILED if unavailable.
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        chained_dir: Optional[str] = None,
    ):
        settings = get_settings()
        self.model_path = model_path if model_path is not None else settings.VISION_MODEL_PATH
        self.chained_dir = chained_dir if chained_dir is not None else settings.VISION_CHAINED_MODELS_DIR
        self._mode = "NONE"  # SINGLE_5CLASS | CHAINED_YOLO11 | NONE
        self._model = None
        self._chained_models: Dict[str, Any] = {}
        self._status = "UNINITIALIZED"
        self._error: Optional[str] = None
        self._model_name: Optional[str] = None
        self._check_and_prepare_status()

    def _resolve_device(self) -> str:
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"

    def _chained_paths(self) -> Optional[Dict[str, str]]:
        if not self.chained_dir:
            return None
        paths = {k: os.path.join(self.chained_dir, fn) for k, fn in CHAINED_MODEL_FILES.items()}
        if all(os.path.exists(p) for p in paths.values()):
            return paths
        return None

    def _check_and_prepare_status(self) -> None:
        # 1. Explicit single 5-class checkpoint takes precedence if set
        if self.model_path:
            if not os.path.exists(self.model_path):
                self._status = "MODEL_NOT_CONFIGURED"
                self._error = f"Configured model checkpoint not found at '{self.model_path}'."
                self._mode = "NONE"
                return
            if not self.model_path.lower().endswith(".pt"):
                self._status = "UNSUPPORTED_MODEL"
                self._error = f"Unsupported model file format: '{self.model_path}'. Expected a .pt checkpoint."
                self._mode = "NONE"
                return
            self._status = "CONFIGURED"
            self._mode = "SINGLE_5CLASS"
            self._model_name = os.path.basename(self.model_path)
            self._error = None
            return

        # 2. Check 3-stage chained YOLO11 directory
        chained = self._chained_paths()
        if chained:
            self._status = "CONFIGURED"
            self._mode = "CHAINED_YOLO11"
            self._model_name = "chained_yolo11(yolo11n+helmet11s+plate11n)"
            self._error = None
            return

        self._status = "MODEL_NOT_CONFIGURED"
        self._mode = "NONE"
        self._error = (
            "No custom 5-class YOLO11s checkpoint or chained YOLO11 weights configured."
        )

    def load(self) -> bool:
        if self._status == "READY":
            return True

        self._check_and_prepare_status()
        if self._status != "CONFIGURED":
            return False

        try:
            from ultralytics import YOLO

            if self._mode == "SINGLE_5CLASS":
                model = YOLO(self.model_path)
                raw_names = getattr(model, "names", {}) or {}
                canonical_present = {
                    canonicalize_class_name(str(name)) for name in raw_names.values()
                }
                missing = [c for c in CANONICAL_CLASSES if c not in canonical_present]
                if missing:
                    self._status = "UNSUPPORTED_MODEL"
                    self._error = (
                        f"Checkpoint '{self.model_path}' is missing required classes: {', '.join(missing)}."
                    )
                    self._model = None
                    return False
                self._model = model
                self._status = "READY"
                self._error = None
                return True

            if self._mode == "CHAINED_YOLO11":
                paths = self._chained_paths()
                if not paths:
                    self._status = "MODEL_NOT_CONFIGURED"
                    return False
                self._chained_models = {
                    "coco": YOLO(paths["coco"]),
                    "helmet": YOLO(paths["helmet"]),
                    "plate": YOLO(paths["plate"]),
                }
                self._status = "READY"
                self._error = None
                return True

            return False
        except Exception as e:
            logger.error(f"Failed to load YOLO detector: {e}", exc_info=True)
            self._status = "MODEL_LOAD_FAILED"
            self._error = f"Failed to initialize YOLO detector: {e}"
            self._model = None
            self._chained_models = {}
            return False

    def get_status(self) -> Dict[str, Any]:
        if self._status == "CONFIGURED":
            self.load()
        return {
            "status": self._status,
            "model_name": self._model_name,
            "error": self._error,
            "classes": CANONICAL_CLASSES,
            "device": self._resolve_device(),
            "mps_available": bool(hasattr(torch.backends, "mps") and torch.backends.mps.is_available()),
            "cuda_available": bool(torch.cuda.is_available()),
        }

    def _run_yolo_boxes(
        self,
        model: Any,
        rgb_image: np.ndarray,
        confidence: float,
        device: str,
        classes_filter: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        kwargs: Dict[str, Any] = {
            "source": rgb_image,
            "conf": confidence,
            "imgsz": 640,
            "device": device,
            "verbose": False,
        }
        if classes_filter is not None:
            kwargs["classes"] = classes_filter
        results = model.predict(**kwargs)
        out: List[Dict[str, Any]] = []
        if results:
            res = results[0]
            names = getattr(res, "names", None) or getattr(model, "names", {})
            boxes = getattr(res, "boxes", None)
            if boxes is not None:
                for i in range(len(boxes)):
                    cls_id = int(boxes.cls[i].item())
                    raw_name = str(names.get(cls_id, cls_id))
                    out.append({
                        "class_id": cls_id,
                        "raw_name": raw_name,
                        "class_name": canonicalize_class_name(raw_name),
                        "confidence": round(float(boxes.conf[i].item()), 4),
                        "bbox": [round(float(v), 2) for v in boxes.xyxy[i].tolist()],
                    })
        return out

    def predict(
        self,
        rgb_image: np.ndarray,
        confidence: float = 0.35,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Runs object detection on an RGB numpy array.
        Never fabricates detections when unavailable.
        """
        if not self.load():
            return [], {
                "model_status": self._status,
                "model_name": self._model_name,
                "error": self._error,
                "device": self._resolve_device(),
            }

        device = self._resolve_device()
        try:
            if self._mode == "SINGLE_5CLASS":
                raw = self._run_yolo_boxes(self._model, rgb_image, confidence, device)
                dets = [
                    {
                        "class_id": d["class_id"],
                        "class_name": d["class_name"],
                        "confidence": d["confidence"],
                        "bbox": d["bbox"],
                    }
                    for d in raw
                ]
                return dets, {
                    "model_status": "READY",
                    "model_name": self._model_name,
                    "error": None,
                    "device": device,
                }

            # CHAINED_YOLO11: Stage 1 (COCO motorcycle=3, person=0), Stage 2 (helmet/face), Stage 3 (plate)
            coco_raw = self._run_yolo_boxes(
                self._chained_models["coco"], rgb_image, confidence, device, classes_filter=[0, 3]
            )
            moto_boxes = [d["bbox"] for d in coco_raw if d["raw_name"] == "motorcycle"]

            detections: List[Dict[str, Any]] = []
            for d in coco_raw:
                if d["raw_name"] == "motorcycle":
                    detections.append({
                        "class_id": 0,
                        "class_name": "motorcycle",
                        "confidence": d["confidence"],
                        "bbox": d["bbox"],
                    })
                elif d["raw_name"] == "person" and _person_near_motorcycle(d["bbox"], moto_boxes):
                    detections.append({
                        "class_id": 1,
                        "class_name": "rider",
                        "confidence": d["confidence"],
                        "bbox": d["bbox"],
                    })

            helmet_raw = self._run_yolo_boxes(self._chained_models["helmet"], rgb_image, confidence, device)
            for d in helmet_raw:
                cname = d["class_name"]
                if cname in ("helmet", "no_helmet"):
                    detections.append({
                        "class_id": 2 if cname == "helmet" else 3,
                        "class_name": cname,
                        "confidence": d["confidence"],
                        "bbox": d["bbox"],
                    })

            plate_raw = self._run_yolo_boxes(self._chained_models["plate"], rgb_image, confidence, device)
            for d in plate_raw:
                detections.append({
                    "class_id": 4,
                    "class_name": "number_plate",
                    "confidence": d["confidence"],
                    "bbox": d["bbox"],
                })

            return detections, {
                "model_status": "READY",
                "model_name": self._model_name,
                "error": None,
                "device": device,
            }
        except Exception as e:
            logger.error(f"YOLO inference failed: {e}", exc_info=True)
            return [], {
                "model_status": "INFERENCE_FAILED",
                "model_name": self._model_name,
                "error": str(e),
                "device": device,
            }
