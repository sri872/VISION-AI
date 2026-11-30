import logging
import threading
from typing import List, Optional
import torch

from app.core.config import get_settings

logger = logging.getLogger("actp.rag.embeddings")


class LocalEmbeddingEngine:
    """
    Lightweight local CPU sentence embedding engine using cached Hugging Face
    all-MiniLM-L6-v2 weights. Never fabricates embeddings if unavailable.
    """

    def __init__(self, model_name: Optional[str] = None):
        settings = get_settings()
        self.model_name = model_name or settings.RAG_EMBEDDING_MODEL
        self._tokenizer = None
        self._model = None
        self._load_attempted = False
        self._available = False
        self._lock = threading.Lock()

    def _load(self) -> bool:
        with self._lock:
            if self._load_attempted:
                return self._available
            self._load_attempted = True
            try:
                from transformers import AutoTokenizer, AutoModel

                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.model_name,
                    local_files_only=True,
                )
                self._model = AutoModel.from_pretrained(
                    self.model_name,
                    local_files_only=True,
                )
                self._model.eval()
                self._available = True
                logger.info(f"Loaded local embedding model '{self.model_name}' (CPU).")
            except Exception as e:
                logger.warning(f"Local embedding model '{self.model_name}' unavailable ({e}); falling back to lexical retrieval.")
                self._tokenizer = None
                self._model = None
                self._available = False
            return self._available

    def is_available(self) -> bool:
        return self._load()

    def embed_texts(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not texts:
            return []
        if not self._load():
            return None

        encoded = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        )
        with torch.no_grad():
            outputs = self._model(**encoded)
            token_embeddings = outputs.last_hidden_state
            mask = encoded["attention_mask"].unsqueeze(-1).expand(token_embeddings.size()).float()
            summed = torch.sum(token_embeddings * mask, dim=1)
            counts = torch.clamp(mask.sum(dim=1), min=1e-9)
            mean_pooled = summed / counts
            normalized = torch.nn.functional.normalize(mean_pooled, p=2, dim=1)
        return [[round(float(x), 6) for x in vec] for vec in normalized.tolist()]
