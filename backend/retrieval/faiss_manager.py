import os
import pickle
from typing import Union, List, Dict, Any
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from backend.config import settings
from backend.utils.logger import logger

class FAISSManager:
    """
    FAISS Vector Store Manager supporting cosine similarity, incremental indexing,
    persistence, metadata mapping, and CRUD document vector operations.
    """
    def __init__(self):
        self.dimension = 384  # all-MiniLM-L6-v2 vector size
        self.index_path = settings.FAISS_INDEX_PATH
        self.meta_path = settings.FAISS_META_PATH
        
        self.model = None
        self.index = None
        self.metadata: List[Dict[str, Any]] = []
        
        self._load_or_create()

    def _get_model(self) -> SentenceTransformer:
        if self.model is None:
            logger.info(f"Loading embedding model: {settings.DENSE_MODEL_NAME}")
            self.model = SentenceTransformer(settings.DENSE_MODEL_NAME)
        return self.model

    def _load_or_create(self):
        # FIX: Ensure parent directories exist and handle missing or corrupt index safely
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        if self.index_path.exists() and self.meta_path.exists():
            try:
                self.load_index()
                logger.info(f"Loaded existing FAISS index with {self.index.ntotal} vectors.")
            except Exception as e:
                logger.error(f"Failed to load FAISS index: {e}. Recreating empty index...")
                self.create_index()
        else:
            self.create_index()

    def create_index(self):
        """Create a new FAISS IndexFlatIP (Inner Product = Cosine similarity when normalized)."""
        self.index = faiss.IndexFlatIP(self.dimension)
        self.metadata = []
        self.save_index()

    def encode(self, texts: List[str]) -> np.ndarray:
        """Embed text and L2-normalize vectors for cosine similarity."""
        model = self._get_model()
        try:
            embeddings = model.encode(
                texts,
                convert_to_numpy=True,
                show_progress_bar=False,
                normalize_embeddings=True
            )
        except TypeError:
            embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
            faiss.normalize_L2(embeddings)
        return np.array(embeddings, dtype=np.float32)

    def add_documents(self, chunks: List[Dict[str, Any]]) -> int:
        """Add new chunks to vector store."""
        if not chunks:
            return 0

        texts = [chunk.get("content", chunk.get("text", "")) for chunk in chunks]
        embeddings = self.encode(texts)

        if self.index is None:
            self.create_index()

        self.index.add(embeddings)
        self.metadata.extend(chunks)
        self.save_index()

        logger.info(f"Added {len(chunks)} chunks to FAISS store.")
        return len(chunks)

    def delete_document(self, document_id: Union[str, int]):
        """
        # FIX: Support both string ObjectIds and integer IDs when deleting vectors
        """
        if not self.metadata or not self.index:
            return

        target_id_str = str(document_id)
        new_metadata = []
        keep_indices = []

        for idx, meta in enumerate(self.metadata):
            curr_id = str(meta.get("document_id", ""))
            if curr_id != target_id_str:
                keep_indices.append(idx)
                new_metadata.append(meta)

        if len(keep_indices) == len(self.metadata):
            return  # No changes

        if not keep_indices:
            self.create_index()
            return

        # Reconstruct remaining vectors
        current_vectors = np.zeros((len(keep_indices), self.dimension), dtype=np.float32)
        for new_idx, old_idx in enumerate(keep_indices):
            current_vectors[new_idx] = self.index.reconstruct(old_idx)

        new_index = faiss.IndexFlatIP(self.dimension)
        new_index.add(current_vectors)

        self.index = new_index
        self.metadata = new_metadata
        self.save_index()
        logger.info(f"Deleted document_id '{target_id_str}' from FAISS. Remaining: {self.index.ntotal}")

    def update_document(self, document_id: Union[str, int], new_chunks: List[Dict[str, Any]]):
        """Incremental update: delete old vectors, insert new ones."""
        self.delete_document(document_id)
        self.add_documents(new_chunks)

    def similarity_search(self, query: str, top_k: int = 15) -> List[Dict[str, Any]]:
        """Perform dense vector cosine similarity search."""
        if not self.index or self.index.ntotal == 0:
            return []

        query_vec = self.encode([query])
        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query_vec, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.metadata):
                continue
            meta = dict(self.metadata[idx])
            meta["score"] = float(score)
            results.append(meta)

        return results

    def save_index(self):
        """Persist FAISS index and metadata to disk."""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        if self.index is not None:
            faiss.write_index(self.index, str(self.index_path))
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.metadata, f)

    def load_index(self):
        """Load index and metadata from disk with FileNotFoundError handling."""
        if not self.index_path.exists() or not self.meta_path.exists():
            raise FileNotFoundError("FAISS index or metadata file does not exist.")
        self.index = faiss.read_index(str(self.index_path))
        with open(self.meta_path, "rb") as f:
            self.metadata = pickle.load(f)

faiss_manager = FAISSManager()
