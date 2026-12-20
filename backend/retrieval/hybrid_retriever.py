from typing import List, Dict, Any, Optional
from backend.config import settings
from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever
from backend.utils.logger import logger

class HybridRetriever:
    """
    Enterprise Hybrid Retrieval implementing Reciprocal Rank Fusion (RRF)
    between Dense Vector Search (FAISS) and Sparse Keyword Search (BM25).
    Follows Praveen Kumar Dora, IJCESEN 2024 architecture.
    """
    def __init__(self, rrf_k: Optional[int] = None, dense_weight: Optional[float] = None, sparse_weight: Optional[float] = None):
        self.rrf_k = rrf_k or settings.RRF_K
        self.dense_weight = dense_weight or settings.DENSE_WEIGHT
        self.sparse_weight = sparse_weight or settings.SPARSE_WEIGHT

    def reciprocal_rank_fusion(
        self,
        dense_results: List[Dict[str, Any]],
        sparse_results: List[Dict[str, Any]],
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Calculates RRF score for every chunk present in either ranking.
        RRF_score(chunk) = w_dense * (1 / (k + rank_dense)) + w_sparse * (1 / (k + rank_sparse))
        """
        rrf_scores: Dict[str, float] = {}
        chunk_map: Dict[str, Dict[str, Any]] = {}

        # Process Dense Ranks
        for rank, chunk in enumerate(dense_results, start=1):
            cid = str(chunk.get("chunk_id", f"dense_{rank}"))
            chunk_map[cid] = chunk
            rrf_score = self.dense_weight * (1.0 / (self.rrf_k + rank))
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf_score

        # Process Sparse Ranks
        for rank, chunk in enumerate(sparse_results, start=1):
            cid = str(chunk.get("chunk_id", f"sparse_{rank}"))
            if cid not in chunk_map:
                chunk_map[cid] = chunk
            rrf_score = self.sparse_weight * (1.0 / (self.rrf_k + rank))
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf_score

        # Sort chunks by fused RRF score
        sorted_cids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)

        final_chunks = []
        for cid in sorted_cids[:top_k]:
            item = dict(chunk_map[cid])
            item["rrf_score"] = float(rrf_scores[cid])
            item["score"] = item["rrf_score"]
            final_chunks.append(item)

        return final_chunks

    def retrieve(
        self,
        query: str,
        dense_top_k: Optional[int] = None,
        sparse_top_k: Optional[int] = None,
        final_top_k: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        d_top = dense_top_k or settings.DENSE_TOP_K
        s_top = sparse_top_k or settings.SPARSE_TOP_K
        f_top = final_top_k or settings.HYBRID_TOP_K

        dense_results = faiss_manager.similarity_search(query, top_k=d_top)
        sparse_results = bm25_retriever.keyword_search(query, top_k=s_top)

        logger.info(f"Hybrid Retrieval: Query='{query}' -> Dense found {len(dense_results)}, Sparse found {len(sparse_results)}")

        hybrid_results = self.reciprocal_rank_fusion(dense_results, sparse_results, top_k=f_top)
        return hybrid_results

hybrid_retriever = HybridRetriever()
