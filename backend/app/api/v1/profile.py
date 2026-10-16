from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.schemas.user import UserResponse, UserProfileUpdate
from backend.app.services.audit_service import AuditService

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user

@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    profile_in: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if profile_in.full_name is not None:
        current_user.full_name = profile_in.full_name
    if profile_in.phone is not None:
        current_user.phone = profile_in.phone
    if profile_in.preferred_language is not None:
        current_user.preferred_language = profile_in.preferred_language
    if profile_in.timezone is not None:
        current_user.timezone = profile_in.timezone
        
    await db.commit()
    await db.refresh(current_user)
    
    await AuditService.log_action(
        db=db,
        action="PROFILE_UPDATED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="USER",
        target_id=current_user.id,
        details="User updated permitted profile fields"
    )
    return current_user
