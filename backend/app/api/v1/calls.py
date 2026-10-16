from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.contact import Contact
from backend.app.models.message import Message
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.schemas.call import (
    CallScheduleCreate,
    CallScheduleUpdate,
    CallScheduleResponse,
    CallLogResponse,
    CallMetricsResponse
)
from backend.app.services.telephony_service import TelephonyService
from backend.app.services.audit_service import AuditService

router = APIRouter()

@router.get("/metrics", response_model=CallMetricsResponse)
async def get_user_call_metrics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Calculates live metrics exclusively from real database records."""
    # Scheduled pending
    sched_res = await db.execute(
        select(func.count(CallSchedule.id)).where(
            CallSchedule.user_id == current_user.id,
            CallSchedule.status.in_([CallStatus.SCHEDULED, CallStatus.QUEUED, CallStatus.INITIATING])
        )
    )
    scheduled_pending = sched_res.scalar() or 0

    # Total completed calls
    comp_res = await db.execute(
        select(func.count(CallLog.id), func.sum(CallLog.duration_seconds)).where(
            CallLog.user_id == current_user.id,
            CallLog.status == CallStatus.COMPLETED
        )
    )
    comp_row = comp_res.first()
    completed_calls = comp_row[0] or 0
    total_seconds = comp_row[1] or 0.0

    # Failed calls
    failed_res = await db.execute(
        select(func.count(CallLog.id)).where(
            CallLog.user_id == current_user.id,
            CallLog.status == CallStatus.FAILED
        )
    )
    failed_calls = failed_res.scalar() or 0

    total_calls = completed_calls + failed_calls
    success_rate = round((completed_calls / total_calls * 100.0), 1) if total_calls > 0 else 0.0

    return CallMetricsResponse(
        total_calls=total_calls,
        completed_calls=completed_calls,
        failed_calls=failed_calls,
        scheduled_pending=scheduled_pending,
        success_rate_percent=success_rate,
        total_duration_minutes=round(total_seconds / 60.0, 1)
    )

@router.post("/schedule", response_model=CallScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_call_schedule(
    schedule_in: CallScheduleCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Verify contact belongs to user
    c_res = await db.execute(
        select(Contact).where(Contact.id == schedule_in.contact_id, Contact.user_id == current_user.id)
    )
    contact = c_res.scalars().first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    # If message_id provided, verify ownership
    if schedule_in.message_id:
        m_res = await db.execute(
            select(Message).where(Message.id == schedule_in.message_id, Message.user_id == current_user.id)
        )
        msg = m_res.scalars().first()
        if not msg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")

    # Duplicate check: same contact at approximately the same minute
    dup_res = await db.execute(
        select(CallSchedule).where(
            CallSchedule.user_id == current_user.id,
            CallSchedule.contact_id == schedule_in.contact_id,
            CallSchedule.status == CallStatus.SCHEDULED,
            CallSchedule.scheduled_time == schedule_in.scheduled_time
        )
    )
    if dup_res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A call is already scheduled for this contact at the exact same time."
        )

    schedule = CallSchedule(
        user_id=current_user.id,
        contact_id=schedule_in.contact_id,
        message_id=schedule_in.message_id,
        audio_asset_id=schedule_in.audio_asset_id,
        scheduled_time=schedule_in.scheduled_time,
        timezone=schedule_in.timezone,
        language=schedule_in.language,
        voice_identifier=schedule_in.voice_identifier,
        status=CallStatus.SCHEDULED
    )
    db.add(schedule)
    await db.commit()
    await db.refresh(schedule)

    await AuditService.log_action(
        db=db,
        action="CALL_SCHEDULED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CALL_SCHEDULE",
        target_id=schedule.id,
        details=f"Scheduled call for contact {contact.name} ({contact.phone})"
    )

    # Reload with relations
    res = await db.execute(
        select(CallSchedule)
        .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
        .where(CallSchedule.id == schedule.id)
    )
    return res.scalars().first()

@router.get("/schedules", response_model=List[CallScheduleResponse])
async def list_schedules(
    status_filter: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(CallSchedule)
        .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
        .where(CallSchedule.user_id == current_user.id)
    )
    if status_filter:
        query = query.where(CallSchedule.status == status_filter)
        
    query = query.order_by(CallSchedule.scheduled_time.asc())
    res = await db.execute(query)
    return res.scalars().all()

@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_200_OK)
async def cancel_schedule(
    schedule_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(CallSchedule).where(CallSchedule.id == schedule_id, CallSchedule.user_id == current_user.id)
    )
    schedule = res.scalars().first()
    if not schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled call not found")
        
    if schedule.status in [CallStatus.COMPLETED, CallStatus.IN_PROGRESS]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a call that is {schedule.status.value}"
        )
        
    schedule.status = CallStatus.CANCELLED
    await db.commit()
    
    await AuditService.log_action(
        db=db,
        action="CALL_CANCELLED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CALL_SCHEDULE",
        target_id=schedule.id,
        details="User cancelled scheduled call"
    )
    return {"message": "Call schedule has been cancelled successfully."}

@router.get("/history", response_model=List[CallLogResponse])
async def list_call_history(
    status_filter: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(CallLog)
        .options(selectinload(CallLog.contact))
        .where(CallLog.user_id == current_user.id)
    )
    if status_filter:
        query = query.where(CallLog.status == status_filter)
    if search:
        query = query.where(CallLog.recipient_phone.ilike(f"%{search}%"))
        
    query = query.order_by(CallLog.created_at.desc()).limit(limit)
    res = await db.execute(query)
    return res.scalars().all()

@router.post("/history/{call_log_id}/retry", response_model=CallScheduleResponse)
async def retry_call(
    call_log_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Safely creates a new call schedule for a previously failed call."""
    res = await db.execute(
        select(CallLog).where(CallLog.id == call_log_id, CallLog.user_id == current_user.id)
    )
    log = res.scalars().first()
    if not log or not log.contact_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Eligible call record not found for retry")
        
    new_schedule = CallSchedule(
        user_id=current_user.id,
        contact_id=log.contact_id,
        message_id=log.message_id,
        scheduled_time=datetime.now(timezone.utc),
        timezone="Asia/Kolkata",
        status=CallStatus.SCHEDULED,
        language="en",
        voice_identifier="alloy"
    )
    db.add(new_schedule)
    await db.commit()
    await db.refresh(new_schedule)
    
    # Reload with relations
    res = await db.execute(
        select(CallSchedule)
        .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
        .where(CallSchedule.id == new_schedule.id)
    )
    return res.scalars().first()
