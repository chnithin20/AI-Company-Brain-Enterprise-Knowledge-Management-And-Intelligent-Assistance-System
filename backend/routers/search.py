from fastapi import APIRouter, Depends, Query
from typing import Optional

from backend.database import get_database
from backend.models import User
from backend.auth import get_current_user
from backend.retrieval.hybrid_retriever import hybrid_retriever

router = APIRouter(prefix="/search", tags=["Search"])

@router.get("/document")
async def search_documents(
    q: str = Query(..., min_length=1, description="Search query"),
    department: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
    db=Depends(get_database),
    current_user: User = Depends(get_current_user)
):
    """
    Search document chunks directly using Hybrid Search (FAISS + BM25 + RRF).
    Returns matched chunks, document titles, pages, and relevance scores.
    """
    results = hybrid_retriever.retrieve(q, final_top_k=limit)

    # Filter by department if requested
    if department and department != "All":
        results = [r for r in results if r.get("department") == department]

    formatted_results = []
    for r in results:
        formatted_results.append({
            "chunk_id": r.get("chunk_id"),
            "document_id": str(r.get("document_id", "")),
            "filename": r.get("filename"),
            "department": r.get("department"),
            "page_number": r.get("page_number"),
            "score": round(r.get("score", 0.0), 4),
            "snippet": r.get("content", "")[:300] + "..."
        })

    return {
        "query": q,
        "total_matches": len(formatted_results),
        "results": formatted_results
    }
