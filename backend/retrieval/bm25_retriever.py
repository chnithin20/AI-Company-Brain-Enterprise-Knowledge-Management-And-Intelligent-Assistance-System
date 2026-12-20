import pickle
from typing import List, Dict, Any, Union
from rank_bm25 import BM25Okapi
from backend.config import settings
from backend.utils.helpers import simple_tokenize
from backend.utils.logger import logger

class BM25Retriever:
    """
    BM25 Sparse Keyword Retrieval Manager.
    Maintains tokenized corpus, metadata array, and BM25 index with persistence.
    """
    def __init__(self):
        self.bm25_path = settings.BM25_INDEX_PATH
        self.meta_path = settings.BM25_META_PATH

        self.corpus_chunks: List[Dict[str, Any]] = []
        self.tokenized_corpus: List[List[str]] = []
        self.bm25: BM25Okapi = None

        self._load_or_create()

    def _load_or_create(self):
        # FIX: Ensure parent directories exist and handle missing or corrupt index safely
        self.bm25_path.parent.mkdir(parents=True, exist_ok=True)
        if self.bm25_path.exists() and self.meta_path.exists():
            try:
                self.load()
                logger.info(f"Loaded existing BM25 index with {len(self.corpus_chunks)} document chunks.")
            except Exception as e:
                logger.error(f"Failed loading BM25 store: {e}. Rebuilding empty index.")
                self.build_bm25([])
        else:
            self.build_bm25([])

    def tokenize(self, text: str) -> List[str]:
        return simple_tokenize(text)

    def build_bm25(self, chunks: List[Dict[str, Any]]):
        self.corpus_chunks = chunks
        self.tokenized_corpus = [self.tokenize(c.get("content", c.get("text", ""))) for c in chunks]
        if self.tokenized_corpus:
            self.bm25 = BM25Okapi(self.tokenized_corpus)
        else:
            self.bm25 = None
        self.save()

    def add_documents(self, chunks: List[Dict[str, Any]]):
        if not chunks:
            return
        self.corpus_chunks.extend(chunks)
        new_tokenized = [self.tokenize(c.get("content", c.get("text", ""))) for c in chunks]
        self.tokenized_corpus.extend(new_tokenized)
        if self.tokenized_corpus:
            self.bm25 = BM25Okapi(self.tokenized_corpus)
        self.save()
        logger.info(f"Added {len(chunks)} chunks to BM25 store.")

    def delete_document(self, document_id: Union[str, int]):
        """
        # FIX: Support both string ObjectIds and integer IDs when deleting chunks
        """
        target_id_str = str(document_id)
        new_chunks = []
        new_tokenized = []
        for chunk, tok in zip(self.corpus_chunks, self.tokenized_corpus):
            if str(chunk.get("document_id", "")) != target_id_str:
                new_chunks.append(chunk)
                new_tokenized.append(tok)

        self.corpus_chunks = new_chunks
        self.tokenized_corpus = new_tokenized
        if self.tokenized_corpus:
            self.bm25 = BM25Okapi(self.tokenized_corpus)
        else:
            self.bm25 = None
        self.save()
        logger.info(f"Deleted document '{target_id_str}' from BM25. Remaining: {len(self.corpus_chunks)}")

    def keyword_search(self, query: str, top_k: int = 15) -> List[Dict[str, Any]]:
        if not self.bm25 or not self.corpus_chunks:
            return []

        tokenized_query = self.tokenize(query)
        if not tokenized_query:
            return []

        scores = self.bm25.get_scores(tokenized_query)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

        results = []
        max_score = max(scores) if len(scores) > 0 and max(scores) > 0 else 1.0

        for idx in top_indices:
            score = scores[idx]
            if score <= 0:
                continue
            meta = dict(self.corpus_chunks[idx])
            meta["score"] = float(score / max_score)
            meta["raw_bm25_score"] = float(score)
            results.append(meta)

        return results

    def save(self):
        self.bm25_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.bm25_path, "wb") as f:
            pickle.dump(self.bm25, f)
        with open(self.meta_path, "wb") as f:
            pickle.dump((self.corpus_chunks, self.tokenized_corpus), f)

    def load(self):
        if not self.bm25_path.exists() or not self.meta_path.exists():
            raise FileNotFoundError("BM25 index or metadata file not found.")
        with open(self.bm25_path, "rb") as f:
            self.bm25 = pickle.load(f)
        with open(self.meta_path, "rb") as f:
            self.corpus_chunks, self.tokenized_corpus = pickle.load(f)

bm25_retriever = BM25Retriever()
