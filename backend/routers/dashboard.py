import datetime
from fastapi import APIRouter, Depends
from beanie import PydanticObjectId

from backend.database import get_database
from backend.models import User, DocumentItem, QueryLog, Department
from backend.auth import get_current_user
from backend.retrieval.faiss_manager import faiss_manager

router = APIRouter(prefix="/dashboard", tags=["Enterprise Dashboard"])

@router.get("/stats")
async def get_dashboard_stats(
    db=Depends(get_database),
    current_user: User = Depends(get_current_user)
):
    """
    Returns enterprise analytics and metrics for dashboard cards and charts from MongoDB.
    """
    total_docs = await DocumentItem.find(DocumentItem.is_active == True).count()
    total_users = await User.find(User.is_active == True).count()
    total_departments = await Department.count() or 5

    today_start = datetime.datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    queries_today = await QueryLog.find(QueryLog.timestamp >= today_start).count()
    total_queries = await QueryLog.count()

    vector_count = faiss_manager.index.ntotal if faiss_manager.index else 0

    # Latest 5 uploads
    latest_docs = (
        await DocumentItem.find(DocumentItem.is_active == True)
        .sort("-upload_time")
        .limit(5)
        .to_list()
    )
    latest_uploads = [
        {
            "id": str(doc.id),
            "filename": doc.filename,
            "department": doc.department,
            "file_type": doc.file_type,
            "upload_time": doc.upload_time.isoformat()
        }
        for doc in latest_docs
    ]

    # Recent 5 queries
    recent_q = (
        await QueryLog.find_all()
        .sort("-timestamp")
        .limit(5)
        .to_list()
    )
    recent_queries = []
    for q in recent_q:
        user = None
        if q.user_id:
            try:
                user = await User.get(PydanticObjectId(q.user_id))
            except Exception:
                user = await User.find_one(User.email == q.user_id)

        recent_queries.append({
            "id": str(q.id),
            "user": user.full_name if user else "Anonymous",
            "query": q.query_text,
            "retrieval_type": q.retrieval_type,
            "confidence": q.confidence_score,
            "timestamp": q.timestamp.isoformat()
        })

    # Department breakdown chart data
    try:
        dept_counts_raw = await DocumentItem.aggregate([
            {"$match": {"is_active": True}},
            {"$group": {"_id": "$department", "count": {"$sum": 1}}}
        ]).to_list()
        department_chart = [
            {"department": item["_id"] or "General", "count": item["count"]}
            for item in dept_counts_raw
        ]
    except Exception:
        # Fallback in case of mock/unsupported aggregation
        all_active = await DocumentItem.find(DocumentItem.is_active == True).to_list()
        counts_dict = {}
        for d in all_active:
            dept = d.department or "General"
            counts_dict[dept] = counts_dict.get(dept, 0) + 1
        department_chart = [{"department": k, "count": v} for k, v in counts_dict.items()]

    # Retrieval strategy breakdown chart data
    try:
        strat_counts_raw = await QueryLog.aggregate([
            {"$group": {"_id": "$retrieval_type", "count": {"$sum": 1}}}
        ]).to_list()
        retrieval_chart = [
            {"strategy": item["_id"] or "Hybrid", "count": item["count"]}
            for item in strat_counts_raw
        ]
    except Exception:
        all_queries = await QueryLog.find_all().to_list()
        strat_dict = {}
        for q in all_queries:
            st = q.retrieval_type or "Hybrid"
            strat_dict[st] = strat_dict.get(st, 0) + 1
        retrieval_chart = [{"strategy": k, "count": v} for k, v in strat_dict.items()]

    return {
        "cards": {
            "documents_uploaded": total_docs,
            "users": total_users,
            "departments": total_departments,
            "queries_today": queries_today,
            "total_queries": total_queries,
            "vector_count": vector_count
        },
        "latest_uploads": latest_uploads,
        "recent_queries": recent_queries,
        "charts": {
            "department_breakdown": department_chart,
            "retrieval_breakdown": retrieval_chart
        }
    }
