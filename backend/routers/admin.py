from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List, Union
from beanie import PydanticObjectId

from backend.database import get_database
from backend.models import User, AuditLog, DocumentItem
from backend.auth import allow_admin
from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever

router = APIRouter(prefix="/admin", tags=["Admin Management"])

class UserRoleUpdate(BaseModel):
    user_id: Union[str, int]
    role: str  # Admin, Manager, Employee
    department: Optional[str] = None
    is_active: Optional[bool] = None

@router.get("/users")
async def list_all_users(
    db=Depends(get_database),
    current_user: User = Depends(allow_admin)
):
    users = await User.find_all().sort("-created_at").to_list()
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "department": u.department,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat()
        }
        for u in users
    ]

@router.put("/users/update")
async def update_user_role(
    update_data: UserRoleUpdate,
    db=Depends(get_database),
    current_user: User = Depends(allow_admin)
):
    user = None
    # Lookup by Beanie ObjectId or id string
    try:
        user = await User.get(PydanticObjectId(str(update_data.user_id)))
    except Exception:
        pass

    if not user:
        user = await User.find_one(User.email == str(update_data.user_id))

    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if update_data.role and update_data.role in ["Admin", "Manager", "Employee"]:
        user.role = update_data.role
    if update_data.department:
        user.department = update_data.department
    if update_data.is_active is not None:
        user.is_active = update_data.is_active

    await user.save()

    log = AuditLog(
        user_id=str(current_user.id),
        action="ADMIN_UPDATE_USER",
        details=f"Updated User {user.email} (Role: {user.role}, Dept: {user.department}, Active: {user.is_active})"
    )
    await log.insert()

    return {"message": f"User '{user.email}' updated successfully."}

@router.get("/logs")
async def get_audit_logs(
    limit: int = 50,
    db=Depends(get_database),
    current_user: User = Depends(allow_admin)
):
    logs = await AuditLog.find_all().sort("-timestamp").limit(limit).to_list()
    result = []
    for log in logs:
        u = None
        if log.user_id:
            try:
                u = await User.get(PydanticObjectId(log.user_id))
            except Exception:
                u = await User.find_one(User.email == log.user_id)

        result.append({
            "id": str(log.id),
            "user": u.email if u else "System",
            "action": log.action,
            "details": log.details,
            "timestamp": log.timestamp.isoformat()
        })
    return {"logs": result}

@router.get("/system-status")
async def get_system_status(
    db=Depends(get_database),
    current_user: User = Depends(allow_admin)
):
    faiss_vectors = faiss_manager.index.ntotal if faiss_manager.index else 0
    bm25_chunks = len(bm25_retriever.corpus_chunks)
    active_docs = await DocumentItem.find(DocumentItem.is_active == True).count()

    return {
        "faiss_vector_count": faiss_vectors,
        "bm25_chunk_count": bm25_chunks,
        "active_documents": active_docs,
        "index_synced": faiss_vectors == bm25_chunks,
        "faiss_index_file": str(faiss_manager.index_path),
        "bm25_index_file": str(bm25_retriever.bm25_path)
    }
