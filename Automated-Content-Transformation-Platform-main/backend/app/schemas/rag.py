from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RAGHealthResponse(BaseModel):
    status: str
    embedding_model: str
    semantic_available: bool
    retrieval_mode: str
    lexical_weight: float
    semantic_weight: float
    total_indexed_chunks: int
    document_chunks_indexed: int
    vision_chunks_indexed: int
    llm_provider: str
    llm_available: bool


class IndexResultResponse(BaseModel):
    source_kind: str
    source_id: str
    chunks_indexed: int
    semantic_embeddings_computed: bool
    message: str


class RAGQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    source_types: Optional[List[str]] = Field(
        default=None,
        description="Optional filter: DOCUMENT, VISION, OCR",
    )
    document_ids: Optional[List[str]] = None
    vision_analysis_ids: Optional[List[str]] = None
    top_k: int = Field(default=5, ge=1, le=20)
    auto_index: bool = Field(
        default=True,
        description="Automatically index unindexed documents/vision analyses before querying",
    )


class RAGCitationItem(BaseModel):
    citation_id: str
    source_category: str = Field(..., description="DOCUMENT or VISION")
    source_type: str
    source_id: str
    filename: str
    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    page_number: Optional[int] = None
    analysis_id: Optional[str] = None
    analysis_type: Optional[str] = None
    video_timestamp_sec: Optional[float] = None
    extraction_method: str
    reliability_status: str
    created_at: Optional[str] = None


class RetrievedEvidenceItem(BaseModel):
    knowledge_chunk_id: str
    citation_id: str
    source_type: str
    filename: str
    content: str
    lexical_score: float
    semantic_score: float
    hybrid_score: float
    reliability_status: str
    page_number: Optional[int] = None
    video_timestamp_sec: Optional[float] = None


class RAGVerificationSummary(BaseModel):
    overall_status: str
    total_claims: int
    supported_claims: int
    partially_supported: int
    unsupported_claims: int
    contradicted_claims: int
    factual_consistency_score: float
    claim_details: List[Dict[str, Any]] = Field(default_factory=list)


class RAGQueryResponse(BaseModel):
    id: str
    question: str
    source_filters: Dict[str, Any] = Field(default_factory=dict)
    answer: str
    answer_status: str
    retrieval_mode: str
    generation_provider: str
    citations: List[RAGCitationItem] = Field(default_factory=list)
    retrieved_evidence: List[RetrievedEvidenceItem] = Field(default_factory=list)
    verification_summary: RAGVerificationSummary
    latency_ms: float
    created_at: datetime

    class Config:
        from_attributes = True


class IndexedSourceSummary(BaseModel):
    source_kind: str
    source_id: str
    title_or_filename: str
    chunk_count: int
    reliability_statuses: List[str]
    last_indexed_at: Optional[datetime] = None
