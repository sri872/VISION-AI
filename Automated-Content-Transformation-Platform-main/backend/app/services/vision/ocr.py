import logging
from typing import List, Dict, Any, Optional
import cv2
import numpy as np

from app.core.config import get_settings
from app.services.vision.preprocessing import preprocess_plate_crop

logger = logging.getLogger("actp.vision.ocr")

LOW_CONFIDENCE_THRESHOLD = 0.45


class PlateOCRService:
    """
    Independent EasyOCR service for number plate crops and standalone images.
    Runs on CPU (gpu=False) for Apple Silicon compatibility.
    """

    def __init__(self, languages: Optional[List[str]] = None):
        settings = get_settings()
        if languages is not None:
            self.languages = languages
        else:
            self.languages = [lang.strip() for lang in settings.VISION_OCR_LANGUAGES.split(",") if lang.strip()] or ["en"]
        self._reader = None
        self._init_error: Optional[str] = None

    def _get_reader(self):
        if self._reader is not None:
            return self._reader
        if self._init_error is not None:
            return None
        try:
            import easyocr

            self._reader = easyocr.Reader(self.languages, gpu=False, verbose=False)
            return self._reader
        except Exception as e:
            logger.error(f"Failed to initialize EasyOCR reader: {e}", exc_info=True)
            self._init_error = str(e)
            return None

    def is_available(self) -> bool:
        try:
            import easyocr  # noqa: F401
            return self._init_error is None
        except ImportError:
            return False

    def _run_easyocr(self, image_array: np.ndarray) -> List[Dict[str, Any]]:
        reader = self._get_reader()
        if reader is None:
            return []
        raw_results = reader.readtext(image_array, detail=1, paragraph=False)
        segments: List[Dict[str, Any]] = []
        for item in raw_results:
            if len(item) < 3:
                continue
            bbox, text, conf = item[0], str(item[1]).strip(), float(item[2])
            if not text:
                continue
            serialized_bbox = [[round(float(pt[0]), 1), round(float(pt[1]), 1)] for pt in bbox]
            segments.append({
                "text": text,
                "confidence": round(conf, 4),
                "bbox": serialized_bbox,
            })
        segments.sort(key=lambda s: s["confidence"], reverse=True)
        return segments

    def read_plate_crop(
        self,
        rgb_image: np.ndarray,
        bbox: List[float],
    ) -> Dict[str, Any]:
        """Runs preprocessing + EasyOCR on a detected plate crop."""
        gray_crop, prep_meta = preprocess_plate_crop(rgb_image, bbox, upscale_factor=2)
        if not prep_meta.get("valid_crop") or gray_crop.size == 0:
            return {
                "source_type": "PLATE_CROP",
                "plate_text": "UNREADABLE",
                "confidence": 0.0,
                "is_unreadable": True,
                "low_confidence": True,
                "crop_bbox": bbox,
                "preprocessing": prep_meta,
                "raw_segments": [],
            }

        segments = self._run_easyocr(gray_crop)
        if not segments:
            return {
                "source_type": "PLATE_CROP",
                "plate_text": "UNREADABLE",
                "confidence": 0.0,
                "is_unreadable": True,
                "low_confidence": True,
                "crop_bbox": prep_meta.get("clamped_bbox", bbox),
                "preprocessing": prep_meta,
                "raw_segments": [],
            }

        joined_text = " ".join(s["text"] for s in segments).strip()
        best_conf = max(s["confidence"] for s in segments)
        return {
            "source_type": "PLATE_CROP",
            "plate_text": joined_text or "UNREADABLE",
            "confidence": round(best_conf, 4),
            "is_unreadable": not bool(joined_text),
            "low_confidence": best_conf < LOW_CONFIDENCE_THRESHOLD,
            "crop_bbox": prep_meta.get("clamped_bbox", bbox),
            "preprocessing": prep_meta,
            "raw_segments": segments,
        }

    def read_standalone_image(self, rgb_image: np.ndarray) -> Dict[str, Any]:
        """Runs standalone EasyOCR on a full image (e.g., cropped plate or document image)."""
        gray = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
        prep_meta = {
            "valid_crop": True,
            "width": int(rgb_image.shape[1]),
            "height": int(rgb_image.shape[0]),
            "grayscale": True,
            "upscale_factor": 1,
        }
        segments = self._run_easyocr(gray)
        if not segments:
            return {
                "source_type": "FULL_IMAGE",
                "plate_text": "UNREADABLE",
                "confidence": 0.0,
                "is_unreadable": True,
                "low_confidence": True,
                "crop_bbox": None,
                "preprocessing": prep_meta,
                "raw_segments": [],
            }

        joined_text = " ".join(s["text"] for s in segments).strip()
        best_conf = max(s["confidence"] for s in segments)
        return {
            "source_type": "FULL_IMAGE",
            "plate_text": joined_text or "UNREADABLE",
            "confidence": round(best_conf, 4),
            "is_unreadable": not bool(joined_text),
            "low_confidence": best_conf < LOW_CONFIDENCE_THRESHOLD,
            "crop_bbox": None,
            "preprocessing": prep_meta,
            "raw_segments": segments,
        }
