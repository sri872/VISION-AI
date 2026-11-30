from typing import Optional, List, Dict, Any
from sqlalchemy import String, Float, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, generate_uuid, TimestampMixin


class VisionAnalysis(Base, TimestampMixin):
    """Persisted record of a Computer Vision, Video, or OCR analysis job."""

    __tablename__ = "vision_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    analysis_type: Mapped[str] = mapped_column(String(24), nullable=False)  # IMAGE, VIDEO, OCR_ONLY
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(24), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False)  # COMPLETED, DEGRADED, FAILED
    model_status: Mapped[str] = mapped_column(String(32), nullable=False)  # READY, MODEL_NOT_CONFIGURED, MODEL_LOAD_FAILED, OCR_ONLY
    model_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.35, nullable=False)

    detections: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    ocr_results: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    violations: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    timeline: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    evidence_artifacts: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
