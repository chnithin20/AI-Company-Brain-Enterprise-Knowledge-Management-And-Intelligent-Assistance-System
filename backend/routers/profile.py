from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from beanie import PydanticObjectId

from backend.database import get_database
from backend.models import User
from backend.auth import get_current_user, get_password_hash, verify_password

router = APIRouter(prefix="/profile", tags=["Profile"])

class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    department: Optional[str] = None
    current_password: Optional[str] = None
    new_password: Optional[str] = None

@router.get("")
async def get_user_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "department": current_user.department,
        "created_at": current_user.created_at.isoformat()
    }

@router.put("")
async def update_user_profile(
    profile_data: ProfileUpdate,
    db=Depends(get_database),
    current_user: User = Depends(get_current_user)
):
    user = await User.get(PydanticObjectId(str(current_user.id)))
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if profile_data.full_name:
        user.full_name = profile_data.full_name
    if profile_data.department:
        user.department = profile_data.department

    if profile_data.new_password:
        if not profile_data.current_password or not verify_password(profile_data.current_password, user.hashed_password):
            raise HTTPException(status_code=400, detail="Incorrect current password provided.")
        user.hashed_password = get_password_hash(profile_data.new_password)

    await user.save()

    return {
        "message": "Profile updated successfully.",
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "department": user.department
        }
    }
