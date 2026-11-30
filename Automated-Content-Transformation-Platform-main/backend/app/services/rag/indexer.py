from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.db.models.document import Document, DocumentChunk
from app.db.models.vision import VisionAnalysis
from app.db.models.rag import KnowledgeChunk
from app.services.rag.embeddings import LocalEmbeddingEngine


class KnowledgeIndexService:
    """Indexes DocumentChunks and VisionAnalysis records into unified KnowledgeChunks."""

    def __init__(self, embedding_engine: LocalEmbeddingEngine):
        self.embedding_engine = embedding_engine

    def _compute_embeddings(self, records: List[KnowledgeChunk]) -> bool:
        if not records:
            return False
        vectors = self.embedding_engine.embed_texts([r.content for r in records])
        if not vectors or len(vectors) != len(records):
            return False
        for rec, vec in zip(records, vectors):
            rec.embedding = vec
        return True

    def delete_document_index(self, db: Session, document_id: str) -> int:
        deleted = (
            db.query(KnowledgeChunk)
            .filter(KnowledgeChunk.document_id == document_id)
            .delete(synchronize_session=False)
        )
        db.commit()
        return int(deleted)

    def delete_vision_index(self, db: Session, vision_analysis_id: str) -> int:
        deleted = (
            db.query(KnowledgeChunk)
            .filter(KnowledgeChunk.vision_analysis_id == vision_analysis_id)
            .delete(synchronize_session=False)
        )
        db.commit()
        return int(deleted)

    def index_document(self, db: Session, document_id: str) -> Tuple[int, bool]:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            raise AppException(status_code=404, code="DOCUMENT_NOT_FOUND", detail=f"Document '{document_id}' not found.")

        db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == document_id).delete(synchronize_session=False)

        doc_chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .all()
        )
        extraction_method = doc.file_type or doc.source_type
        new_records: List[KnowledgeChunk] = []

        if doc_chunks:
            for ch in doc_chunks:
                new_records.append(
                    KnowledgeChunk(
                        source_type="DOCUMENT_CHUNK",
                        source_id=doc.id,
                        document_id=doc.id,
                        document_chunk_id=ch.id,
                        filename=doc.title,
                        page_number=ch.page_number,
                        extraction_method=extraction_method,
                        reliability_status="CONFIRMED",
                        content=ch.text,
                        meta_info={
                            "chunk_index": ch.chunk_index,
                            "section_heading": ch.section_heading,
                            "source_type": doc.source_type,
                        },
                    )
                )
        elif doc.cleaned_text:
            new_records.append(
                KnowledgeChunk(
                    source_type="DOCUMENT_CHUNK",
                    source_id=doc.id,
                    document_id=doc.id,
                    filename=doc.title,
                    page_number=1,
                    extraction_method=extraction_method,
                    reliability_status="CONFIRMED",
                    content=doc.cleaned_text,
                    meta_info={"source_type": doc.source_type},
                )
            )

        emb_ok = self._compute_embeddings(new_records)
        db.add_all(new_records)
        db.commit()
        return len(new_records), emb_ok

    def index_vision_analysis(self, db: Session, analysis_id: str) -> Tuple[int, bool]:
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if not analysis:
            raise AppException(status_code=404, code="VISION_ANALYSIS_NOT_FOUND", detail=f"Vision analysis '{analysis_id}' not found.")

        db.query(KnowledgeChunk).filter(KnowledgeChunk.vision_analysis_id == analysis_id).delete(synchronize_session=False)

        new_records: List[KnowledgeChunk] = []

        # 1. Summary & model status record (honest about MODEL_NOT_CONFIGURED)
        summary_text = (
            f"Vision {analysis.analysis_type} analysis of '{analysis.original_filename}' "
            f"(status: {analysis.processing_status}, detector_status: {analysis.model_status}). "
        )
        if analysis.error_message:
            summary_text += f"Note: {analysis.error_message}"
        else:
            summary_text += (
                f"Detections: {len(analysis.detections or [])}, "
                f"OCR reads: {len(analysis.ocr_results or [])}, "
                f"Violation assessments: {len(analysis.violations or [])}."
            )

        new_records.append(
            KnowledgeChunk(
                source_type="VISION_SUMMARY",
                source_id=analysis.id,
                vision_analysis_id=analysis.id,
                filename=analysis.original_filename,
                extraction_method=analysis.model_name or "VisionPipeline",
                reliability_status="MODEL_UNAVAILABLE" if analysis.model_status != "READY" else "CONFIRMED",
                content=summary_text,
                meta_info={
                    "analysis_type": analysis.analysis_type,
                    "model_status": analysis.model_status,
                },
            )
        )

        # 2. Real OCR records
        for idx, ocr in enumerate(analysis.ocr_results or []):
            plate_text = ocr.get("plate_text", "UNREADABLE")
            conf = ocr.get("confidence", 0.0)
            ts = ocr.get("timestamp_sec")
            reliability = "UNCERTAIN" if (ocr.get("is_unreadable") or ocr.get("low_confidence")) else "OCR_EXTRACTED"
            text = (
                f"OCR extraction on '{analysis.original_filename}' ({ocr.get('source_type', 'IMAGE')}): "
                f"text='{plate_text}', confidence={conf:.2f}, unreadable={ocr.get('is_unreadable', False)}."
            )
            new_records.append(
                KnowledgeChunk(
                    source_type="VISION_OCR",
                    source_id=analysis.id,
                    vision_analysis_id=analysis.id,
                    filename=analysis.original_filename,
                    video_timestamp_sec=ts,
                    extraction_method="EasyOCR",
                    reliability_status=reliability,
                    content=text,
                    meta_info={"ocr_index": idx, "analysis_type": analysis.analysis_type},
                )
            )

        # 3. Real Violation assessments
        for idx, viol in enumerate(analysis.violations or []):
            v_status = viol.get("status", "UNCERTAIN")
            v_conf = viol.get("confidence", 0.0)
            ts = viol.get("timestamp_sec")
            plate_part = f" Linked plate: {viol.get('plate_text')}." if viol.get("plate_text") else ""
            text = (
                f"Violation assessment on '{analysis.original_filename}': status={v_status}, "
                f"helmet_status={viol.get('helmet_status')}, confidence={v_conf:.2f}. "
                f"{viol.get('rationale', '')}{plate_part}"
            )
            reliability = (
                "MODEL_UNAVAILABLE"
                if v_status == "MODEL_UNAVAILABLE"
                else ("UNCERTAIN" if v_status in ("UNCERTAIN", "INSUFFICIENT_EVIDENCE") else "CONFIRMED")
            )
            new_records.append(
                KnowledgeChunk(
                    source_type="VISION_VIOLATION",
                    source_id=analysis.id,
                    vision_analysis_id=analysis.id,
                    filename=analysis.original_filename,
                    video_timestamp_sec=ts,
                    extraction_method=analysis.model_name or "SpatialAssociation",
                    reliability_status=reliability,
                    content=text,
                    meta_info={"violation_index": idx, "analysis_type": analysis.analysis_type},
                )
            )

        # 4. Real Video timeline observations (only frames with detections/OCR)
        for t in analysis.timeline or []:
            if t.get("detection_count", 0) > 0 or t.get("ocr_plates"):
                ts = t.get("timestamp_sec")
                text = (
                    f"Video observation in '{analysis.original_filename}' at {ts}s (frame {t.get('frame_index')}): "
                    f"{t.get('detection_count', 0)} detections, {t.get('violation_count', 0)} violations, "
                    f"plates={t.get('ocr_plates', [])}."
                )
                new_records.append(
                    KnowledgeChunk(
                        source_type="VIDEO_TIMELINE",
                        source_id=analysis.id,
                        vision_analysis_id=analysis.id,
                        filename=analysis.original_filename,
                        video_timestamp_sec=ts,
                        extraction_method="OpenCV+YOLO",
                        reliability_status="CONFIRMED",
                        content=text,
                        meta_info={"frame_index": t.get("frame_index"), "analysis_type": analysis.analysis_type},
                    )
                )

        emb_ok = self._compute_embeddings(new_records)
        db.add_all(new_records)
        db.commit()
        return len(new_records), emb_ok

    def sync_all_unindexed(self, db: Session) -> Dict[str, int]:
        indexed_doc_ids = {
            row[0]
            for row in db.query(KnowledgeChunk.document_id)
            .filter(KnowledgeChunk.document_id.isnot(None))
            .distinct()
            .all()
        }
        indexed_vis_ids = {
            row[0]
            for row in db.query(KnowledgeChunk.vision_analysis_id)
            .filter(KnowledgeChunk.vision_analysis_id.isnot(None))
            .distinct()
            .all()
        }

        docs_added = 0
        for doc in db.query(Document).all():
            if doc.id not in indexed_doc_ids:
                cnt, _ = self.index_document(db, doc.id)
                docs_added += cnt

        vis_added = 0
        for vis in db.query(VisionAnalysis).all():
            if vis.id not in indexed_vis_ids:
                cnt, _ = self.index_vision_analysis(db, vis.id)
                vis_added += cnt

        return {"document_chunks_added": docs_added, "vision_chunks_added": vis_added}
