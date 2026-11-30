from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class DetectionItem(BaseModel):
    class_id: int
    class_name: str
    confidence: float
    bbox: List[float] = Field(..., description="[x1, y1, x2, y2] in pixel coordinates")
    frame_index: Optional[int] = None
    timestamp_sec: Optional[float] = None


class OCRSegment(BaseModel):
    text: str
    confidence: float
    bbox: List[List[float]] = Field(default_factory=list)


class OCRResultItem(BaseModel):
    source_type: str = Field(..., description="PLATE_CROP or FULL_IMAGE")
    plate_text: str
    confidence: float
    is_unreadable: bool = False
    low_confidence: bool = False
    crop_bbox: Optional[List[float]] = None
    preprocessing: Dict[str, Any] = Field(default_factory=dict)
    raw_segments: List[OCRSegment] = Field(default_factory=list)
    frame_index: Optional[int] = None
    timestamp_sec: Optional[float] = None


class ViolationAssessmentItem(BaseModel):
    rider_index: Optional[int] = None
    motorcycle_index: Optional[int] = None
    plate_index: Optional[int] = None
    status: str = Field(
        ...,
        description="CONFIRMED_VIOLATION, NO_VIOLATION, UNCERTAIN, INSUFFICIENT_EVIDENCE, or MODEL_UNAVAILABLE",
    )
    helmet_status: str = Field(..., description="HELMET, NO_HELMET, UNKNOWN, or UNAVAILABLE")
    confidence: float = 0.0
    plate_text: Optional[str] = None
    plate_confidence: Optional[float] = None
    rationale: str
    evidence_refs: List[str] = Field(default_factory=list)
    frame_index: Optional[int] = None
    timestamp_sec: Optional[float] = None


class EvidenceArtifactItem(BaseModel):
    name: str
    content_type: str
    size_bytes: int
    url: str


class VisionHealthResponse(BaseModel):
    status: str
    detector_status: str
    detector_model_name: Optional[str] = None
    detector_classes: List[str]
    ocr_available: bool
    ocr_engine: str
    device: str
    mps_available: bool
    cuda_available: bool


class VisionAnalysisResponse(BaseModel):
    id: str
    analysis_type: str
    original_filename: str
    file_type: str
    file_hash: str
    processing_status: str
    model_status: str
    model_name: Optional[str] = None
    confidence_threshold: float
    detections: List[DetectionItem] = Field(default_factory=list)
    ocr_results: List[OCRResultItem] = Field(default_factory=list)
    violations: List[ViolationAssessmentItem] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)
    timeline: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_artifacts: List[EvidenceArtifactItem] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
