import time
from typing import Dict, Any, Generator, Tuple
from backend.retrieval.query_router import query_router
from backend.retrieval.reranker import reranker
from backend.rag.hallucination import hallucination_mitigator
from backend.rag.context_builder import build_rag_context
from backend.rag.prompt_builder import build_grounded_prompt
from backend.llm.provider import llm_provider
from backend.utils.logger import logger

FALLBACK_ANSWER = "I couldn't find this information in the enterprise knowledge base."

class RAGPipeline:
    """
    Enterprise RAG Pipeline combining Query Routing, Hybrid Retrieval, Reranking,
    Hallucination Mitigation, Grounded Prompting, and Source Citation.
    """
    def answer_query(self, query: str) -> Dict[str, Any]:
        start_time = time.time()

        # Step 1: Query Router & Retrieval
        retrieval_strategy, candidate_chunks = query_router.execute_retrieval(query)

        # FIX: Explicit fallback guard when retrieval returns 0 candidate results
        if not candidate_chunks:
            exec_time = round(time.time() - start_time, 2)
            return {
                "query": query,
                "retrieval_type": retrieval_strategy,
                "answer": FALLBACK_ANSWER,
                "confidence_score": 0.0,
                "sources": [],
                "execution_time_seconds": exec_time
            }

        # Step 2: Reranker (Top 10 -> Top 5)
        reranked_chunks = reranker.rerank(query, candidate_chunks, top_k=5)

        # Step 3: Hallucination Mitigation Check
        is_relevant, confidence_score = hallucination_mitigator.evaluate_retrieval(reranked_chunks)

        if not is_relevant or not reranked_chunks:
            exec_time = round(time.time() - start_time, 2)
            return {
                "query": query,
                "retrieval_type": retrieval_strategy,
                "answer": FALLBACK_ANSWER,
                "confidence_score": confidence_score if is_relevant else 0.0,
                "sources": [],
                "execution_time_seconds": exec_time
            }

        # Step 4: Context Builder & Sources Citation
        context_str, sources = build_rag_context(reranked_chunks)

        # Step 5: Grounded Prompt Builder
        prompt = build_grounded_prompt(query, context_str)

        # Step 6: LLM Generation
        answer = llm_provider.generate_response(prompt)

        exec_time = round(time.time() - start_time, 2)

        return {
            "query": query,
            "retrieval_type": retrieval_strategy,
            "answer": answer,
            "confidence_score": confidence_score,
            "sources": sources,
            "execution_time_seconds": exec_time
        }

    def stream_answer_query(self, query: str) -> Tuple[Dict[str, Any], Generator[str, None, None]]:
        start_time = time.time()

        retrieval_strategy, candidate_chunks = query_router.execute_retrieval(query)

        # FIX: Immediate fallback generator when retrieval returns 0 chunks
        if not candidate_chunks:
            meta = {
                "query": query,
                "retrieval_type": retrieval_strategy,
                "confidence_score": 0.0,
                "sources": [],
                "execution_time_seconds": round(time.time() - start_time, 2)
            }
            def empty_gen():
                yield FALLBACK_ANSWER
            return meta, empty_gen()

        reranked_chunks = reranker.rerank(query, candidate_chunks, top_k=5)
        is_relevant, confidence_score = hallucination_mitigator.evaluate_retrieval(reranked_chunks)

        if not is_relevant or not reranked_chunks:
            meta = {
                "query": query,
                "retrieval_type": retrieval_strategy,
                "confidence_score": confidence_score if is_relevant else 0.0,
                "sources": [],
                "execution_time_seconds": round(time.time() - start_time, 2)
            }
            def fallback_gen():
                yield FALLBACK_ANSWER
            return meta, fallback_gen()

        context_str, sources = build_rag_context(reranked_chunks)
        prompt = build_grounded_prompt(query, context_str)

        meta = {
            "query": query,
            "retrieval_type": retrieval_strategy,
            "confidence_score": confidence_score,
            "sources": sources,
            "execution_time_seconds": round(time.time() - start_time, 2)
        }

        stream_gen = llm_provider.generate_stream(prompt)
        return meta, stream_gen

rag_pipeline = RAGPipeline()
