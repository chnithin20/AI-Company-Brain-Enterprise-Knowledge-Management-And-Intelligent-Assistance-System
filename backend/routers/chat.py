from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Optional
import json

from backend.database import get_database
from backend.models import User, QueryLog
from backend.auth import get_current_user
from backend.rag.pipeline import rag_pipeline
from backend.utils.logger import logger

router = APIRouter(prefix="/chat", tags=["Chat Assistant"])

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Employee question")
    stream: Optional[bool] = False

@router.post("/query")
async def process_chat_query(
    request: QueryRequest,
    db=Depends(get_database),
    current_user: User = Depends(get_current_user)
):
    """
    Executes the Hybrid RAG pipeline for the employee's query.
    Logs interaction to MongoDB QueryLog collection via Beanie ODM.
    """
    if request.stream:
        meta, stream_gen = rag_pipeline.stream_answer_query(request.query)

        # Save query log after stream initialization
        log = QueryLog(
            user_id=str(current_user.id),
            query_text=request.query,
            retrieval_type=meta["retrieval_type"],
            confidence_score=meta["confidence_score"],
            answer_preview="Streaming response...",
            sources_json=meta["sources"]
        )
        await log.insert()

        def event_stream():
            yield f"data: {json.dumps({'type': 'meta', 'meta': meta})}\n\n"
            for token in stream_gen:
                yield f"data: {json.dumps({'type': 'token', 'token': token})}\n\n"
            yield f"data: [DONE]\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    # Non-streamed response
    result = rag_pipeline.answer_query(request.query)

    # Save search query history in DB
    log = QueryLog(
        user_id=str(current_user.id),
        query_text=request.query,
        retrieval_type=result["retrieval_type"],
        confidence_score=result["confidence_score"],
        answer_preview=result["answer"][:250],
        sources_json=result.get("sources", [])
    )
    await log.insert()

    return result

@router.get("/history")
async def get_chat_history(
    limit: int = Query(20, ge=1, le=100),
    db=Depends(get_database),
    current_user: User = Depends(get_current_user)
):
    """Returns chat query history for the logged-in user from MongoDB."""
    queries = (
        await QueryLog.find(QueryLog.user_id == str(current_user.id))
        .sort("-timestamp")
        .limit(limit)
        .to_list()
    )

    history = []
    for q in queries:
        history.append({
            "id": str(q.id),
            "query": q.query_text,
            "retrieval_type": q.retrieval_type,
            "confidence_score": q.confidence_score,
            "answer_preview": q.answer_preview,
            "sources": q.sources_json or [],
            "timestamp": q.timestamp.isoformat()
        })

    return {"history": history}
