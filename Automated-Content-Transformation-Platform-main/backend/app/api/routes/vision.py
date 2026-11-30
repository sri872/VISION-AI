from typing import List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.vision import (
    VisionHealthResponse,
    VisionAnalysisResponse,
    EvidenceArtifactItem,
)
from app.services.vision.service import get_vision_service, VisionService

router = APIRouter(prefix="/vision", tags=["Computer Vision & OCR"])


@router.get("/health", response_model=VisionHealthResponse)
def vision_health(service: VisionService = Depends(get_vision_service)):
    return service.get_health()


@router.post("/analyze/image", response_model=VisionAnalysisResponse, status_code=status.HTTP_201_CREATED)
async def analyze_image(
    file: UploadFile = File(...),
    confidence: Optional[float] = Form(default=None, ge=0.05, le=0.95),
    enable_ocr: bool = Form(default=True),
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    content = await file.read()
    return service.analyze_image(
        db=db,
        filename=file.filename or "image.png",
        content_bytes=content,
        confidence=confidence,
        enable_ocr=enable_ocr,
    )


@router.post("/analyze/video", response_model=VisionAnalysisResponse, status_code=status.HTTP_201_CREATED)
async def analyze_video(
    file: UploadFile = File(...),
    confidence: Optional[float] = Form(default=None, ge=0.05, le=0.95),
    frame_interval: Optional[int] = Form(default=None, ge=1, le=120),
    enable_ocr: bool = Form(default=True),
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    content = await file.read()
    return service.analyze_video(
        db=db,
        filename=file.filename or "video.mp4",
        content_bytes=content,
        confidence=confidence,
        frame_interval=frame_interval,
        enable_ocr=enable_ocr,
    )


@router.post("/ocr", response_model=VisionAnalysisResponse, status_code=status.HTTP_201_CREATED)
async def standalone_ocr(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    content = await file.read()
    return service.run_ocr_only(
        db=db,
        filename=file.filename or "image.png",
        content_bytes=content,
    )


@router.get("/analyses", response_model=List[VisionAnalysisResponse])
def list_analyses(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    return service.list_analyses(db=db, limit=limit)


@router.get("/analyses/{analysis_id}", response_model=VisionAnalysisResponse)
def get_analysis(
    analysis_id: str,
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    return service.get_analysis(db=db, analysis_id=analysis_id)


@router.get("/analyses/{analysis_id}/evidence")
def get_analysis_evidence(
    analysis_id: str,
    artifact: Optional[str] = Query(default=None, description="Artifact filename to download/view"),
    db: Session = Depends(get_db),
    service: VisionService = Depends(get_vision_service),
):
    record = service.get_analysis(db=db, analysis_id=analysis_id)
    if not artifact:
        return [EvidenceArtifactItem(**item) for item in (record.evidence_artifacts or [])]

    file_path = service.evidence.get_artifact_path(analysis_id, artifact)
    media_type = "video/mp4" if artifact.endswith(".mp4") else "image/png"
    return FileResponse(path=file_path, media_type=media_type, filename=artifact)
