from typing import List, Dict, Any
from sentence_transformers import CrossEncoder
from backend.config import settings
from backend.utils.logger import logger

class Reranker:
    """
    CrossEncoder Reranker using cross-encoder/ms-marco-MiniLM-L-6-v2.
    Takes candidate chunks and reranks them based on deep contextual query-chunk similarity.
    """
    def __init__(self):
        self.model = None
        self._load_attempted = False

    def _get_model(self):
        if self.model is not None:
            return self.model
        if self._load_attempted:
            return None

        self._load_attempted = True
        # Try local cache first for instant offline loading
        try:
            self.model = CrossEncoder(settings.RERANKER_MODEL_NAME, local_files_only=True)
            logger.info(f"[OK] Loaded CrossEncoder Reranker from local cache: {settings.RERANKER_MODEL_NAME}")
            return self.model
        except Exception:
            pass

        try:
            logger.info(f"Loading CrossEncoder Reranker: {settings.RERANKER_MODEL_NAME}")
            self.model = CrossEncoder(settings.RERANKER_MODEL_NAME)
            return self.model
        except Exception as e:
            logger.warning(f"Could not load CrossEncoder ({e}). Falling back to Hybrid RRF ranking.")
            return None

    def rerank(self, query: str, chunks: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        if not chunks:
            return []

        try:
            model = self._get_model()
            if model is None:
                return chunks[:top_k]
            # FIX: Fallback to 'text' if 'content' key is absent
            pairs = [[query, chunk.get("content", chunk.get("text", ""))] for chunk in chunks]
            scores = model.predict(pairs)

            for chunk, score in zip(chunks, scores):
                chunk["rerank_score"] = float(score)
                chunk["score"] = float(score)

            reranked = sorted(chunks, key=lambda c: c["rerank_score"], reverse=True)
            return reranked[:top_k]

        except Exception as e:
            logger.error(f"Reranker failed: {e}. Falling back to initial retrieval ordering.")
            return chunks[:top_k]

reranker = Reranker()
