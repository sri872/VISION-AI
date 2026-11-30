from typing import Optional, List, Dict, Any
from sqlalchemy import String, Integer, Float, Text, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, generate_uuid, TimestampMixin


class KnowledgeChunk(Base, TimestampMixin):
    """Unified searchable knowledge record indexing DocumentChunks and VisionAnalysis evidence."""

    __tablename__ = "knowledge_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    # DOCUMENT_CHUNK, VISION_SUMMARY, VISION_OCR, VISION_DETECTION, VISION_VIOLATION, VIDEO_TIMELINE
    source_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    document_chunk_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=True, index=True
    )
    vision_analysis_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vision_analyses.id", ondelete="CASCADE"), nullable=True, index=True
    )

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_timestamp_sec: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extraction_method: Mapped[str] = mapped_column(String(64), nullable=False)
    reliability_status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)
    meta_info: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class RAGQueryHistory(Base, TimestampMixin):
    """Persisted history of Hybrid RAG multimodal queries, citations, and verification."""

    __tablename__ = "rag_query_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    source_filters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    answer_status: Mapped[str] = mapped_column(String(32), nullable=False)
    retrieval_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    generation_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    citations: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    retrieved_evidence: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    verification_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
