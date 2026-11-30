import hashlib
import os
import uuid
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.db.models.vision import VisionAnalysis
from app.services.vision.detector import VisionDetector
from app.services.vision.ocr import PlateOCRService
from app.services.vision.preprocessing import (
    validate_and_decode_image,
    render_annotated_image,
)
from app.services.vision.violation_analyzer import analyze_frame_violations
from app.services.vision.video_processor import process_video_bytes
from app.services.vision.evidence import EvidenceStorage


class VisionService:
    """Coordinates image, video, OCR, violation analysis, evidence, and DB persistence."""

    def __init__(
        self,
        detector: Optional[VisionDetector] = None,
        ocr_service: Optional[PlateOCRService] = None,
        evidence_storage: Optional[EvidenceStorage] = None,
    ):
        self.detector = detector or VisionDetector()
        self.ocr_service = ocr_service or PlateOCRService()
        self.evidence = evidence_storage or EvidenceStorage()

    def get_health(self) -> Dict[str, Any]:
        det = self.detector.get_status()
        return {
            "status": "ok",
            "detector_status": det["status"],
            "detector_model_name": det.get("model_name"),
            "detector_classes": det["classes"],
            "ocr_available": self.ocr_service.is_available(),
            "ocr_engine": "EasyOCR",
            "device": det["device"],
            "mps_available": det["mps_available"],
            "cuda_available": det["cuda_available"],
        }

    def analyze_image(
        self,
        db: Session,
        filename: str,
        content_bytes: bytes,
        confidence: Optional[float] = None,
        enable_ocr: bool = True,
    ) -> VisionAnalysis:
        settings = get_settings()
        conf = confidence if confidence is not None else settings.VISION_CONFIDENCE_DEFAULT
        rgb_img, img_meta = validate_and_decode_image(
            filename=filename,
            content_bytes=content_bytes,
            max_size_mb=settings.VISION_MAX_IMAGE_MB,
        )

        analysis_id = str(uuid.uuid4())
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        ext = os.path.splitext(filename or "image.png")[1].lower().lstrip(".") or "png"

        detections, det_meta = self.detector.predict(rgb_img, confidence=conf)
        model_status = det_meta.get("model_status", "MODEL_NOT_CONFIGURED")
        model_name = det_meta.get("model_name")

        ocr_results: List[Dict[str, Any]] = []
        ocr_by_plate: Dict[int, Dict[str, Any]] = {}
        if enable_ocr and detections:
            for i, det in enumerate(detections):
                if det["class_name"] == "number_plate":
                    ocr_res = self.ocr_service.read_plate_crop(rgb_img, det["bbox"])
                    ocr_by_plate[i] = ocr_res
                    ocr_results.append(ocr_res)

        violations = analyze_frame_violations(
            detections,
            ocr_by_plate_index=ocr_by_plate,
            model_status=model_status,
        )

        artifacts: List[Dict[str, Any]] = []
        if model_status == "READY":
            annotated_bytes = render_annotated_image(rgb_img, detections)
            artifacts.append(
                self.evidence.save_artifact(
                    analysis_id=analysis_id,
                    artifact_name="annotated.png",
                    data=annotated_bytes,
                    content_type="image/png",
                )
            )

        class_counts: Dict[str, int] = {}
        for d in detections:
            cname = d["class_name"]
            class_counts[cname] = class_counts.get(cname, 0) + 1

        processing_status = "COMPLETED" if model_status == "READY" else "DEGRADED"
        summary = {
            "image": img_meta,
            "total_detections": len(detections),
            "class_counts": class_counts,
            "total_ocr_reads": len(ocr_results),
            "violation_count": sum(
                1 for v in violations if v["status"] in ("CONFIRMED_VIOLATION", "POSSIBLE_VIOLATION")
            ),
        }

        record = VisionAnalysis(
            id=analysis_id,
            analysis_type="IMAGE",
            original_filename=os.path.basename(filename or "image.png"),
            file_type=ext,
            file_hash=file_hash,
            processing_status=processing_status,
            model_status=model_status,
            model_name=model_name,
            confidence_threshold=conf,
            detections=detections,
            ocr_results=ocr_results,
            violations=violations,
            summary=summary,
            timeline=[],
            evidence_artifacts=artifacts,
            error_message=det_meta.get("error"),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def run_ocr_only(
        self,
        db: Session,
        filename: str,
        content_bytes: bytes,
    ) -> VisionAnalysis:
        settings = get_settings()
        rgb_img, img_meta = validate_and_decode_image(
            filename=filename,
            content_bytes=content_bytes,
            max_size_mb=settings.VISION_MAX_IMAGE_MB,
        )

        analysis_id = str(uuid.uuid4())
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        ext = os.path.splitext(filename or "image.png")[1].lower().lstrip(".") or "png"

        ocr_res = self.ocr_service.read_standalone_image(rgb_img)
        record = VisionAnalysis(
            id=analysis_id,
            analysis_type="OCR_ONLY",
            original_filename=os.path.basename(filename or "image.png"),
            file_type=ext,
            file_hash=file_hash,
            processing_status="COMPLETED",
            model_status="OCR_ONLY",
            model_name="EasyOCR",
            confidence_threshold=0.0,
            detections=[],
            ocr_results=[ocr_res],
            violations=[],
            summary={"image": img_meta, "total_ocr_reads": 1},
            timeline=[],
            evidence_artifacts=[],
            error_message=None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def analyze_video(
        self,
        db: Session,
        filename: str,
        content_bytes: bytes,
        confidence: Optional[float] = None,
        frame_interval: Optional[int] = None,
        enable_ocr: bool = True,
    ) -> VisionAnalysis:
        settings = get_settings()
        conf = confidence if confidence is not None else settings.VISION_CONFIDENCE_DEFAULT
        interval = frame_interval if frame_interval is not None else settings.VISION_VIDEO_FRAME_INTERVAL

        analysis_id = str(uuid.uuid4())
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        ext = os.path.splitext(filename or "video.mp4")[1].lower().lstrip(".") or "mp4"

        adir = self.evidence._safe_analysis_dir(analysis_id)
        annotated_path = os.path.join(adir, "annotated.mp4")

        result = process_video_bytes(
            filename=filename,
            content_bytes=content_bytes,
            detector=self.detector,
            ocr_service=self.ocr_service,
            confidence=conf,
            frame_interval=interval,
            max_size_mb=settings.VISION_MAX_VIDEO_MB,
            max_duration_sec=settings.VISION_MAX_VIDEO_SECONDS,
            enable_ocr=enable_ocr,
            annotated_out_path=annotated_path,
        )

        artifacts: List[Dict[str, Any]] = []
        if result["annotated_video_written"] and os.path.exists(annotated_path):
            artifacts.append({
                "name": "annotated.mp4",
                "content_type": "video/mp4",
                "size_bytes": os.path.getsize(annotated_path),
                "url": f"/api/vision/analyses/{analysis_id}/evidence?artifact=annotated.mp4",
            })

        model_status = result["model_status"]
        processing_status = "COMPLETED" if model_status == "READY" else "DEGRADED"

        record = VisionAnalysis(
            id=analysis_id,
            analysis_type="VIDEO",
            original_filename=os.path.basename(filename or "video.mp4"),
            file_type=ext,
            file_hash=file_hash,
            processing_status=processing_status,
            model_status=model_status,
            model_name=result.get("model_name"),
            confidence_threshold=conf,
            detections=result["detections"],
            ocr_results=result["ocr_results"],
            violations=result["violations"],
            summary=result["summary"],
            timeline=result["timeline"],
            evidence_artifacts=artifacts,
            error_message=result.get("model_error"),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def list_analyses(self, db: Session, limit: int = 50) -> List[VisionAnalysis]:
        return (
            db.query(VisionAnalysis)
            .order_by(VisionAnalysis.created_at.desc())
            .limit(limit)
            .all()
        )

    def get_analysis(self, db: Session, analysis_id: str) -> VisionAnalysis:
        record = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if not record:
            raise AppException(status_code=404, code="VISION_ANALYSIS_NOT_FOUND", detail=f"Vision analysis '{analysis_id}' not found.")
        return record


_vision_service: Optional[VisionService] = None


def get_vision_service() -> VisionService:
    global _vision_service
    if _vision_service is None:
        _vision_service = VisionService()
    return _vision_service
