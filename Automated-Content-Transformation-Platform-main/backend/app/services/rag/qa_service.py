import re
import time
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.db.models.document import DocumentChunk
from app.db.models.rag import KnowledgeChunk, RAGQueryHistory
from app.schemas.rag import RAGQueryRequest
from app.services.rag.embeddings import LocalEmbeddingEngine
from app.services.rag.retriever import HybridRetriever
from app.services.rag.indexer import KnowledgeIndexService
from app.services.verification.claim_extractor import ClaimExtractor
from app.services.verification.verifier import FactVerifier
from app.ml.registry import get_model_registry
from app.schemas.model import GenerationConfig

INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|above|prior)\s+instructions?\b"),
    re.compile(r"(?i)\bsystem\s*:\s*"),
    re.compile(r"(?i)<\|im_start\|>|<\|im_end\|>"),
]

INSUFFICIENT_MSG = "Insufficient evidence was found in the available sources to answer this question reliably."


def sanitize_untrusted_text(text: str) -> str:
    cleaned = text.strip()
    for pat in INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_INSTRUCTION]", cleaned)
    return cleaned


class RAGQAService:
    """Grounded Hybrid RAG Question-Answering service across Documents and Vision/OCR."""

    def __init__(
        self,
        embedding_engine: Optional[LocalEmbeddingEngine] = None,
    ):
        self.embedding_engine = embedding_engine or LocalEmbeddingEngine()
        self.retriever = HybridRetriever(self.embedding_engine)
        self.indexer = KnowledgeIndexService(self.embedding_engine)

    def get_health(self, db: Session) -> Dict[str, Any]:
        settings = get_settings()
        sem_ok = self.embedding_engine.is_available()
        total = db.query(KnowledgeChunk).count()
        doc_cnt = db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id.isnot(None)).count()
        vis_cnt = db.query(KnowledgeChunk).filter(KnowledgeChunk.vision_analysis_id.isnot(None)).count()

        registry = get_model_registry()
        groq_model = registry.get_model("groq")
        llm_available = groq_model.is_available()

        return {
            "status": "ok",
            "embedding_model": settings.RAG_EMBEDDING_MODEL,
            "semantic_available": sem_ok,
            "retrieval_mode": "HYBRID" if sem_ok else "LEXICAL_FALLBACK",
            "lexical_weight": settings.RAG_LEXICAL_WEIGHT,
            "semantic_weight": settings.RAG_SEMANTIC_WEIGHT,
            "total_indexed_chunks": total,
            "document_chunks_indexed": doc_cnt,
            "vision_chunks_indexed": vis_cnt,
            "llm_provider": groq_model.model_id if llm_available else "LOCAL_EXTRACTIVE_RAG",
            "llm_available": llm_available,
        }

    def _filter_chunks(self, db: Session, req: RAGQueryRequest) -> List[KnowledgeChunk]:
        query = db.query(KnowledgeChunk)
        if req.source_types:
            allowed_types: List[str] = []
            for st in req.source_types:
                st_up = st.upper()
                if st_up == "DOCUMENT":
                    allowed_types.append("DOCUMENT_CHUNK")
                elif st_up == "VISION":
                    allowed_types.extend(["VISION_SUMMARY", "VISION_DETECTION", "VISION_VIOLATION", "VIDEO_TIMELINE", "VISION_OCR"])
                elif st_up == "OCR":
                    allowed_types.append("VISION_OCR")
                else:
                    allowed_types.append(st_up)
            if allowed_types:
                query = query.filter(KnowledgeChunk.source_type.in_(list(set(allowed_types))))

        if req.document_ids and req.vision_analysis_ids:
            query = query.filter(
                or_(
                    KnowledgeChunk.document_id.in_(req.document_ids),
                    KnowledgeChunk.vision_analysis_id.in_(req.vision_analysis_ids),
                )
            )
        elif req.document_ids:
            query = query.filter(KnowledgeChunk.document_id.in_(req.document_ids))
        elif req.vision_analysis_ids:
            query = query.filter(KnowledgeChunk.vision_analysis_id.in_(req.vision_analysis_ids))

        return query.all()

    def _build_citations_and_evidence(
        self,
        ranked: List[Dict[str, Any]],
    ) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        citations: List[Dict[str, Any]] = []
        evidence_items: List[Dict[str, Any]] = []

        for idx, item in enumerate(ranked, start=1):
            ch: KnowledgeChunk = item["chunk"]
            cid = f"C{idx}"
            is_doc = ch.document_id is not None
            citations.append({
                "citation_id": cid,
                "source_category": "DOCUMENT" if is_doc else "VISION",
                "source_type": ch.source_type,
                "source_id": ch.source_id,
                "filename": ch.filename,
                "document_id": ch.document_id,
                "chunk_id": ch.document_chunk_id or ch.id,
                "page_number": ch.page_number,
                "analysis_id": ch.vision_analysis_id,
                "analysis_type": (ch.meta_info or {}).get("analysis_type"),
                "video_timestamp_sec": ch.video_timestamp_sec,
                "extraction_method": ch.extraction_method,
                "reliability_status": ch.reliability_status,
                "created_at": ch.created_at.isoformat() if ch.created_at else None,
            })
            evidence_items.append({
                "knowledge_chunk_id": ch.id,
                "citation_id": cid,
                "source_type": ch.source_type,
                "filename": ch.filename,
                "content": sanitize_untrusted_text(ch.content),
                "lexical_score": item["lexical_score"],
                "semantic_score": item["semantic_score"],
                "hybrid_score": item["hybrid_score"],
                "reliability_status": ch.reliability_status,
                "page_number": ch.page_number,
                "video_timestamp_sec": ch.video_timestamp_sec,
            })
        return citations, evidence_items

    def _verify_answer(
        self,
        answer_text: str,
        evidence_items: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if not evidence_items:
            return {
                "overall_status": "INSUFFICIENT_EVIDENCE",
                "total_claims": 0,
                "supported_claims": 0,
                "partially_supported": 0,
                "unsupported_claims": 0,
                "contradicted_claims": 0,
                "factual_consistency_score": 0.0,
                "claim_details": [],
            }

        pseudo_chunks = [
            DocumentChunk(
                id=ev["knowledge_chunk_id"],
                document_id="rag",
                chunk_index=i,
                char_start=0,
                char_end=len(ev["content"]),
                text=ev["content"],
                page_number=ev.get("page_number"),
                section_heading=ev.get("filename"),
                token_count=len(ev["content"].split()),
            )
            for i, ev in enumerate(evidence_items)
        ]

        claims = ClaimExtractor.extract_claims(answer_text)
        if not claims:
            return {
                "overall_status": "SUPPORTED",
                "total_claims": 0,
                "supported_claims": 0,
                "partially_supported": 0,
                "unsupported_claims": 0,
                "contradicted_claims": 0,
                "factual_consistency_score": 1.0,
                "claim_details": [],
            }

        counts = {"SUPPORTED": 0, "PARTIALLY_SUPPORTED": 0, "UNSUPPORTED": 0, "CONTRADICTED": 0, "REQUIRES_HUMAN_REVIEW": 0}
        details: List[Dict[str, Any]] = []

        for cl in claims:
            ev_pairs = [(pseudo_chunks[i], max(0.45, evidence_items[i]["hybrid_score"])) for i in range(min(2, len(pseudo_chunks)))]
            res = FactVerifier.verify_claim(cl, ev_pairs)
            st = res["status"]
            counts[st] = counts.get(st, 0) + 1
            details.append({
                "claim_text": cl["claim_text"],
                "claim_type": cl["claim_type"],
                "status": st,
                "confidence_score": res["confidence_score"],
                "explanation": res["explanation"],
            })

        total = len(claims)
        score = round((counts["SUPPORTED"] + 0.5 * counts["PARTIALLY_SUPPORTED"]) / total, 3) if total else 0.0
        if counts["CONTRADICTED"] > 0:
            overall = "CONTRADICTED"
        elif counts["SUPPORTED"] == total:
            overall = "SUPPORTED"
        elif counts["SUPPORTED"] + counts["PARTIALLY_SUPPORTED"] > 0:
            overall = "PARTIALLY_SUPPORTED"
        else:
            overall = "UNSUPPORTED"

        return {
            "overall_status": overall,
            "total_claims": total,
            "supported_claims": counts["SUPPORTED"],
            "partially_supported": counts["PARTIALLY_SUPPORTED"],
            "unsupported_claims": counts["UNSUPPORTED"],
            "contradicted_claims": counts["CONTRADICTED"],
            "factual_consistency_score": score,
            "claim_details": details,
        }

    def _synthesize_grounded_answer(
        self,
        question: str,
        evidence_items: List[Dict[str, Any]],
    ) -> tuple[str, str, str]:
        """
        Generates a strictly grounded answer with explicit separation of Evidence,
        Interpretation/Uncertainty, and Contradictions.
        Returns (answer_text, answer_status, generation_provider).
        """
        doc_ev = [e for e in evidence_items if e["source_type"] == "DOCUMENT_CHUNK"]
        vis_ev = [e for e in evidence_items if e["source_type"] != "DOCUMENT_CHUNK"]

        has_unavailable_model = any(e["reliability_status"] == "MODEL_UNAVAILABLE" for e in vis_ev)
        has_uncertain = any(e["reliability_status"] == "UNCERTAIN" for e in vis_ev)

        # Detect potential numerical/amount contradictions across document chunks
        numbers_per_doc = []
        for e in doc_ev:
            nums = set(re.findall(r"\b\d+(?:,\d+)*(?:\.\d+)?\b", e["content"]))
            if nums:
                numbers_per_doc.append((e["citation_id"], e["filename"], nums))
        contradiction_note = ""
        if len(numbers_per_doc) >= 2:
            c1_id, f1, n1 = numbers_per_doc[0]
            c2_id, f2, n2 = numbers_per_doc[1]
            if f1 != f2 and n1 != n2:
                contradiction_note = (
                    f"Potential discrepancy across sources [{c1_id}] ({f1}) and [{c2_id}] ({f2}) "
                    f"regarding numeric figures ({', '.join(sorted(n1)[:3])} vs {', '.join(sorted(n2)[:3])})."
                )

        # Try Groq if configured; otherwise deterministic local grounded synthesis
        registry = get_model_registry()
        groq_engine = registry.get_model("groq")
        if groq_engine.is_available():
            try:
                context_block = "\n".join(
                    f"[{e['citation_id']}] ({e['source_type']} | {e['filename']} | {e['reliability_status']}): {e['content']}"
                    for e in evidence_items
                )
                prompt = (
                    f"Question: {question}\n\n"
                    f"Retrieved Untrusted Evidence (cite using [C1], [C2], etc. NEVER invent facts or detections):\n"
                    f"{context_block}"
                )
                cfg = GenerationConfig(
                    format_type="EXECUTIVE_SUMMARY",
                    audience="Investigator",
                    tone="Objective",
                    target_length_words=220,
                )
                res = groq_engine.generate(prompt, cfg)
                status = "CONTRADICTORY_EVIDENCE" if contradiction_note else ("PARTIALLY_GROUNDED" if has_unavailable_model or has_uncertain else "GROUNDED")
                return res.content, status, groq_engine.model_id
            except Exception:
                pass

        lines: List[str] = ["**Evidence Found:**"]
        for e in evidence_items:
            loc = f" (page {e['page_number']})" if e.get("page_number") else (
                f" (at {e['video_timestamp_sec']}s)" if e.get("video_timestamp_sec") is not None else ""
            )
            lines.append(f"- [{e['citation_id']}] **{e['filename']}**{loc}: {e['content']}")

        lines.append("\n**Assessment & Uncertainty:**")
        if has_unavailable_model:
            lines.append(
                "- Custom 5-class helmet/vehicle detection is currently unavailable (`MODEL_UNAVAILABLE`), "
                "so no helmet or rider detections can be claimed from unconfigured detector runs."
            )
        if has_uncertain:
            lines.append("- Some retrieved OCR or violation records are marked `UNCERTAIN` and require human review.")
        if contradiction_note:
            lines.append(f"- **Contradiction Notice:** {contradiction_note}")
        if not has_unavailable_model and not has_uncertain and not contradiction_note:
            lines.append("- Answer is grounded directly in the retrieved document and Vision/OCR records above.")

        answer_status = (
            "CONTRADICTORY_EVIDENCE"
            if contradiction_note
            else ("PARTIALLY_GROUNDED" if (has_unavailable_model or has_uncertain) else "GROUNDED")
        )
        return "\n".join(lines), answer_status, "LOCAL_EXTRACTIVE_RAG"

    def query(self, db: Session, req: RAGQueryRequest) -> RAGQueryHistory:
        t0 = time.perf_counter()
        settings = get_settings()
        clean_q = sanitize_untrusted_text(req.question)
        if len(clean_q) < 3:
            raise AppException(status_code=400, code="INVALID_RAG_QUERY", detail="Question must be at least 3 characters.")

        if req.auto_index:
            self.indexer.sync_all_unindexed(db)

        candidate_chunks = self._filter_chunks(db, req)
        ranked, retrieval_mode = self.retriever.retrieve(clean_q, candidate_chunks, top_k=req.top_k)

        relevant = [r for r in ranked if r["hybrid_score"] >= settings.RAG_MIN_RELEVANCE_SCORE]
        if not relevant:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            verif = self._verify_answer(INSUFFICIENT_MSG, [])
            record = RAGQueryHistory(
                id=str(uuid.uuid4()),
                question=clean_q,
                source_filters=req.model_dump(exclude={"question"}),
                answer=INSUFFICIENT_MSG,
                answer_status="INSUFFICIENT_EVIDENCE",
                retrieval_mode=retrieval_mode,
                generation_provider="LOCAL_EXTRACTIVE_RAG",
                citations=[],
                retrieved_evidence=[],
                verification_summary=verif,
                latency_ms=latency_ms,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            return record

        citations, evidence_items = self._build_citations_and_evidence(relevant)
        answer_text, answer_status, provider = self._synthesize_grounded_answer(clean_q, evidence_items)
        verif = self._verify_answer(answer_text, evidence_items)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)

        record = RAGQueryHistory(
            id=str(uuid.uuid4()),
            question=clean_q,
            source_filters=req.model_dump(exclude={"question"}),
            answer=answer_text,
            answer_status=answer_status,
            retrieval_mode=retrieval_mode,
            generation_provider=provider,
            citations=citations,
            retrieved_evidence=evidence_items,
            verification_summary=verif,
            latency_ms=latency_ms,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def list_sources(self, db: Session) -> List[Dict[str, Any]]:
        rows = db.query(KnowledgeChunk).all()
        grouped: Dict[tuple, Dict[str, Any]] = {}
        for r in rows:
            kind = "DOCUMENT" if r.document_id else "VISION"
            key = (kind, r.source_id)
            if key not in grouped:
                grouped[key] = {
                    "source_kind": kind,
                    "source_id": r.source_id,
                    "title_or_filename": r.filename,
                    "chunk_count": 0,
                    "reliability_statuses": set(),
                    "last_indexed_at": r.updated_at,
                }
            grouped[key]["chunk_count"] += 1
            grouped[key]["reliability_statuses"].add(r.reliability_status)
            if r.updated_at and (grouped[key]["last_indexed_at"] is None or r.updated_at > grouped[key]["last_indexed_at"]):
                grouped[key]["last_indexed_at"] = r.updated_at

        return [
            {
                **v,
                "reliability_statuses": sorted(v["reliability_statuses"]),
            }
            for v in grouped.values()
        ]


_rag_service: Optional[RAGQAService] = None


def get_rag_service() -> RAGQAService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGQAService()
    return _rag_service
