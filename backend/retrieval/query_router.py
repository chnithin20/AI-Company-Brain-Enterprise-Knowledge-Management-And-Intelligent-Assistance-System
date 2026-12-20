import re
from typing import Tuple, Dict, Any, List
from backend.retrieval.hybrid_retriever import hybrid_retriever
from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever
from backend.utils.logger import logger

class QueryRouter:
    """
    Lightweight Router that analyzes incoming queries and decides the optimal strategy:
    - Sparse (BM25) for keyword-heavy / code / ID references.
    - Dense (FAISS) for long descriptive conceptual natural language questions.
    - Hybrid (Dense + Sparse RRF) for standard/mixed enterprise queries.
    """
    def route_query(self, query: str) -> str:
        q_clean = query.strip()
        words = q_clean.split()
        
        # Rule 1: Code / Document ID / File pattern -> Sparse (BM25)
        # e.g., "HR-102", "DOC_405", "policy.pdf", "ISBN", alphanumeric hyphenated tags
        code_pattern = re.compile(r'\b[A-Za-z]+[-_\d]+\b|\b\w+\.(pdf|docx|txt|csv)\b', re.IGNORECASE)
        if code_pattern.search(q_clean):
            return "Sparse"
            
        # Very short 1-2 word exact queries without question marks
        if len(words) <= 2 and not q_clean.endswith("?"):
            return "Sparse"

        # Rule 2: Long natural language explanation/conceptual questions -> Dense
        nl_starters = ("explain", "describe", "summarize", "why does", "how do I", "what are the details of")
        if q_clean.lower().startswith(nl_starters) or len(words) >= 8:
            return "Dense"

        # Rule 3: Default mixed query -> Hybrid
        return "Hybrid"

    def execute_retrieval(self, query: str) -> Tuple[str, List[Dict[str, Any]]]:
        strategy = self.route_query(query)
        logger.info(f"Query Router selected strategy: {strategy} for query: '{query}'")

        if strategy == "Sparse":
            results = bm25_retriever.keyword_search(query, top_k=10)
        elif strategy == "Dense":
            results = faiss_manager.similarity_search(query, top_k=10)
        else:
            results = hybrid_retriever.retrieve(query)

        return strategy, results

query_router = QueryRouter()
