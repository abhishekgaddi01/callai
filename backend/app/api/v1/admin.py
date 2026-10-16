from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_

from backend.app.api.deps import get_current_admin, get_current_superadmin
from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole, UserStatus
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.models.audit import AuditLog
from backend.app.models.settings import SystemSetting
from backend.app.schemas.user import UserResponse, StatusChangeRequest, RoleChangeRequest
from backend.app.schemas.admin import (
    AdminOverviewMetrics,
    AuditLogResponse,
    SystemSettingResponse,
    SystemSettingUpdate
)
from backend.app.services.audit_service import AuditService

router = APIRouter()

@router.get("/metrics", response_model=AdminOverviewMetrics)
async def get_admin_metrics(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Admin operational metrics calculated dynamically from database."""
    total_users_res = await db.execute(select(func.count(User.id)))
    total_users = total_users_res.scalar() or 0

    active_users_res = await db.execute(select(func.count(User.id)).where(User.status == UserStatus.ACTIVE))
    active_users = active_users_res.scalar() or 0

    total_sched_res = await db.execute(select(func.count(CallSchedule.id)))
    total_schedules = total_sched_res.scalar() or 0

    comp_calls_res = await db.execute(select(func.count(CallLog.id)).where(CallLog.status == CallStatus.COMPLETED))
    calls_completed = comp_calls_res.scalar() or 0

    failed_calls_res = await db.execute(select(func.count(CallLog.id)).where(CallLog.status == CallStatus.FAILED))
    calls_failed = failed_calls_res.scalar() or 0

    return AdminOverviewMetrics(
        total_users=total_users,
        active_users=active_users,
        total_schedules=total_schedules,
        total_calls_completed=calls_completed,
        total_calls_failed=calls_failed,
        system_health_status="HEALTHY",
        provider_status="CONNECTED"
    )

@router.get("/users", response_model=List[UserResponse])
async def list_users(
    search: Optional[str] = Query(None),
    role_filter: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    query = select(User)
    if search:
        query = query.where(
            or_(
                User.email.ilike(f"%{search}%"),
                User.full_name.ilike(f"%{search}%")
            )
        )
    if role_filter:
        query = query.where(User.role == role_filter)
    if status_filter:
        query = query.where(User.status == status_filter)
        
    query = query.order_by(User.created_at.desc())
    res = await db.execute(query)
    return res.scalars().all()

@router.put("/users/{user_id}/status", response_model=UserResponse)
async def update_user_status(
    user_id: int,
    status_in: StatusChangeRequest,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(select(User).where(User.id == user_id))
    target_user = res.scalars().first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    if target_user.role == UserRole.SUPERADMIN and admin.role != UserRole.SUPERADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot alter Super Administrator status")
        
    old_status = target_user.status
    target_user.status = status_in.status
    await db.commit()
    await db.refresh(target_user)
    
    await AuditService.log_action(
        db=db,
        action="USER_STATUS_CHANGE",
        actor_id=admin.id,
        actor_email=admin.email,
        target_type="USER",
        target_id=target_user.id,
        details=f"Changed user status from {old_status} to {status_in.status}. Reason: {status_in.reason or 'None provided'}"
    )
    return target_user

@router.put("/users/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: int,
    role_in: RoleChangeRequest,
    superadmin: User = Depends(get_current_superadmin),
    db: AsyncSession = Depends(get_db)
):
    """Super Administrator only: safely grants or revokes administrative roles."""
    res = await db.execute(select(User).where(User.id == user_id))
    target_user = res.scalars().first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    old_role = target_user.role
    target_user.role = role_in.role
    await db.commit()
    await db.refresh(target_user)
    
    await AuditService.log_action(
        db=db,
        action="USER_ROLE_CHANGE",
        actor_id=superadmin.id,
        actor_email=superadmin.email,
        target_type="USER",
        target_id=target_user.id,
        details=f"Changed user role from {old_role} to {role_in.role}"
    )
    return target_user

@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    )
    return res.scalars().all()

@router.get("/settings", response_model=List[SystemSettingResponse])
async def list_system_settings(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(select(SystemSetting).order_by(SystemSetting.key.asc()))
    return res.scalars().all()

@router.put("/settings/{key}", response_model=SystemSettingResponse)
async def update_system_setting(
    key: str,
    setting_in: SystemSettingUpdate,
    superadmin: User = Depends(get_current_superadmin),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    setting = res.scalars().first()
    if not setting:
        setting = SystemSetting(key=key, value=setting_in.value, description=setting_in.description)
        db.add(setting)
    else:
        setting.value = setting_in.value
        if setting_in.description:
            setting.description = setting_in.description
            
    await db.commit()
    await db.refresh(setting)
    
    await AuditService.log_action(
        db=db,
        action="SYSTEM_SETTING_UPDATED",
        actor_id=superadmin.id,
        actor_email=superadmin.email,
        target_type="SYSTEM_SETTING",
        target_id=key,
        details=f"Updated config key '{key}' to value '{setting_in.value[:30]}...'"
    )
    return setting
