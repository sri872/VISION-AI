from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.db.session import get_db
from app.db.models.rag import RAGQueryHistory
from app.schemas.rag import (
    RAGHealthResponse,
    IndexResultResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    IndexedSourceSummary,
)
from app.services.rag.qa_service import get_rag_service, RAGQAService

router = APIRouter(prefix="/rag", tags=["Hybrid RAG & Multimodal Assistant"])


@router.get("/health", response_model=RAGHealthResponse)
def rag_health(
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    return service.get_health(db)


@router.post("/index/document/{document_id}", response_model=IndexResultResponse)
def index_document(
    document_id: str,
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    count, sem_ok = service.indexer.index_document(db, document_id)
    return IndexResultResponse(
        source_kind="DOCUMENT",
        source_id=document_id,
        chunks_indexed=count,
        semantic_embeddings_computed=sem_ok,
        message=f"Indexed {count} document chunks.",
    )


@router.post("/index/vision/{analysis_id}", response_model=IndexResultResponse)
def index_vision_analysis(
    analysis_id: str,
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    count, sem_ok = service.indexer.index_vision_analysis(db, analysis_id)
    return IndexResultResponse(
        source_kind="VISION",
        source_id=analysis_id,
        chunks_indexed=count,
        semantic_embeddings_computed=sem_ok,
        message=f"Indexed {count} vision knowledge records.",
    )


@router.delete("/index/document/{document_id}")
def delete_document_index(
    document_id: str,
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    deleted = service.indexer.delete_document_index(db, document_id)
    return {"source_kind": "DOCUMENT", "source_id": document_id, "chunks_deleted": deleted}


@router.delete("/index/vision/{analysis_id}")
def delete_vision_index(
    analysis_id: str,
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    deleted = service.indexer.delete_vision_index(db, analysis_id)
    return {"source_kind": "VISION", "source_id": analysis_id, "chunks_deleted": deleted}


@router.post("/query", response_model=RAGQueryResponse, status_code=status.HTTP_201_CREATED)
def query_rag(
    request: RAGQueryRequest,
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    return service.query(db, request)


@router.get("/sources", response_model=List[IndexedSourceSummary])
def list_indexed_sources(
    db: Session = Depends(get_db),
    service: RAGQAService = Depends(get_rag_service),
):
    return service.list_sources(db)


@router.get("/history", response_model=List[RAGQueryResponse])
def list_rag_history(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return (
        db.query(RAGQueryHistory)
        .order_by(RAGQueryHistory.created_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/history/{query_id}", response_model=RAGQueryResponse)
def get_rag_history_item(
    query_id: str,
    db: Session = Depends(get_db),
):
    row = db.query(RAGQueryHistory).filter(RAGQueryHistory.id == query_id).first()
    if not row:
        raise AppException(status_code=404, code="RAG_QUERY_NOT_FOUND", detail=f"RAG query '{query_id}' not found.")
    return row
