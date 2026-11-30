from typing import List, Dict, Any, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import get_settings
from app.db.models.rag import KnowledgeChunk
from app.services.rag.embeddings import LocalEmbeddingEngine


class HybridRetriever:
    """
    Combines TF-IDF lexical similarity with dense embedding cosine similarity.
    Gracefully falls back to lexical-only scoring if semantic embeddings are unavailable.
    """

    def __init__(self, embedding_engine: LocalEmbeddingEngine):
        self.embedding_engine = embedding_engine

    def retrieve(
        self,
        query: str,
        chunks: List[KnowledgeChunk],
        top_k: int = 5,
    ) -> Tuple[List[Dict[str, Any]], str]:
        if not chunks:
            mode = "HYBRID" if self.embedding_engine.is_available() else "LEXICAL_FALLBACK"
            return [], mode

        settings = get_settings()
        lex_w = settings.RAG_LEXICAL_WEIGHT
        sem_w = settings.RAG_SEMANTIC_WEIGHT

        # 1. Lexical TF-IDF scores
        texts = [c.content for c in chunks]
        try:
            vectorizer = TfidfVectorizer(stop_words="english", lowercase=True)
            matrix = vectorizer.fit_transform([query] + texts)
            lex_scores = cosine_similarity(matrix[0], matrix[1:]).flatten()
        except ValueError:
            lex_scores = np.zeros(len(chunks), dtype=float)

        # 2. Semantic embedding scores (when model & chunk embeddings exist)
        semantic_active = False
        sem_scores = np.zeros(len(chunks), dtype=float)

        query_vecs = self.embedding_engine.embed_texts([query])
        if query_vecs and len(query_vecs) == 1:
            q_vec = np.array(query_vecs[0], dtype=float)
            q_norm = np.linalg.norm(q_vec)
            has_any_emb = any(c.embedding is not None and len(c.embedding) == len(q_vec) for c in chunks)
            if q_norm > 0 and has_any_emb:
                semantic_active = True
                for idx, chunk in enumerate(chunks):
                    if chunk.embedding and len(chunk.embedding) == len(q_vec):
                        c_vec = np.array(chunk.embedding, dtype=float)
                        c_norm = np.linalg.norm(c_vec)
                        if c_norm > 0:
                            sim = float(np.dot(q_vec, c_vec) / (q_norm * c_norm))
                            sem_scores[idx] = max(0.0, min(1.0, sim))

        retrieval_mode = "HYBRID" if semantic_active else "LEXICAL_FALLBACK"

        ranked: List[Dict[str, Any]] = []
        for idx, chunk in enumerate(chunks):
            l_score = float(lex_scores[idx])
            s_score = float(sem_scores[idx]) if semantic_active else 0.0
            h_score = (lex_w * l_score + sem_w * s_score) if semantic_active else l_score
            ranked.append({
                "chunk": chunk,
                "lexical_score": round(l_score, 4),
                "semantic_score": round(s_score, 4),
                "hybrid_score": round(h_score, 4),
            })

        ranked.sort(key=lambda item: item["hybrid_score"], reverse=True)
        return ranked[:top_k], retrieval_mode
