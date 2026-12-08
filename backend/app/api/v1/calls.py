import io
import csv
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.contact import Contact
from backend.app.models.message import Message
from backend.app.models.audio import AudioAsset
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.models.consent import ConsentRecord
from backend.app.schemas.call import (
    CallScheduleCreate,
    CallScheduleUpdate,
    CallScheduleResponse,
    CallLogResponse,
    CallMetricsResponse,
    LiveCallComplete,
    CallRescheduleRequest
)
from pydantic import BaseModel, Field
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.services.telephony_service import TelephonyService
from backend.app.services.audit_service import AuditService
from backend.app.services.ai_service import AIService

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

    # If audio_asset_id provided, verify ownership
    if schedule_in.audio_asset_id:
        a_res = await db.execute(
            select(AudioAsset).where(AudioAsset.id == schedule_in.audio_asset_id, AudioAsset.user_id == current_user.id)
        )
        audio = a_res.scalars().first()
        if not audio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio asset not found")

    # Validate future scheduling
    now = datetime.now(timezone.utc)
    target_time = schedule_in.scheduled_time
    if target_time.tzinfo is None:
        target_time = target_time.replace(tzinfo=timezone.utc)
    if target_time < now - timedelta(minutes=2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scheduled time must be in the future."
        )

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
    
    # Regulatory compliance: store consent audit record
    consent_entry = ConsentRecord(
        user_id=current_user.id,
        contact_id=contact.id,
        phone_number=contact.phone,
        consent_type="OUTBOUND_AI_CALL",
        status="GRANTED",
        consent_channel="WEB_PORTAL",
        proof_notes=f"User initiated outbound automated call scheduling to contact {contact.name}"
    )
    db.add(consent_entry)
    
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
    if status_filter and status_filter.strip().upper() != "ALL":
        clean_status = status_filter.strip().upper()
        if clean_status in CallStatus.__members__:
            query = query.where(CallSchedule.status == CallStatus[clean_status])
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid call status filter: {status_filter}"
            )
        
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

@router.post("/schedules/{schedule_id}/reschedule", response_model=CallScheduleResponse)
async def reschedule_call(
    schedule_id: int,
    reschedule_in: CallRescheduleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Reschedules an eligible call to a new future time in the user's timezone."""
    res = await db.execute(
        select(CallSchedule).where(CallSchedule.id == schedule_id, CallSchedule.user_id == current_user.id)
    )
    schedule = res.scalars().first()
    if not schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled call not found")

    if schedule.status == CallStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reschedule a call that is currently in progress."
        )

    now = datetime.now(timezone.utc)
    new_time = reschedule_in.scheduled_time
    if new_time.tzinfo is None:
        new_time = new_time.replace(tzinfo=timezone.utc)
    if new_time < now - timedelta(minutes=2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rescheduled time must be set in the future."
        )

    old_time = schedule.scheduled_time
    schedule.scheduled_time = new_time
    if reschedule_in.timezone:
        schedule.timezone = reschedule_in.timezone
    schedule.status = CallStatus.SCHEDULED
    schedule.attempts_count = 0
    schedule.rescheduled_from_id = schedule.id

    await db.commit()
    await db.refresh(schedule)

    await AuditService.log_action(
        db=db,
        action="CALL_RESCHEDULED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CALL_SCHEDULE",
        target_id=schedule.id,
        details=f"Rescheduled call #{schedule.id} from {old_time.isoformat()} to {new_time.isoformat()} ({schedule.timezone}). Reason: {reschedule_in.reason or 'User requested'}"
    )

    reloaded = await db.execute(
        select(CallSchedule)
        .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
        .where(CallSchedule.id == schedule.id)
    )
    return reloaded.scalars().first()

@router.get("/export-history")
async def export_call_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Exports authenticated user's call history as a structured CSV document."""
    query = (
        select(CallLog)
        .outerjoin(Contact, CallLog.contact_id == Contact.id)
        .options(selectinload(CallLog.contact))
        .where(CallLog.user_id == current_user.id)
        .order_by(CallLog.created_at.desc())
    )
    res = await db.execute(query)
    logs = res.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Call ID", "Contact Name", "Phone", "Date (UTC)", "Duration (Seconds)",
        "Status", "Provider", "Provider SID", "Summary", "Failure Reason"
    ])
    for l in logs:
        contact_name = l.contact.name if l.contact else "Unknown"
        writer.writerow([
            l.id,
            contact_name,
            l.recipient_phone,
            l.created_at.isoformat() if l.created_at else "",
            f"{l.duration_seconds:.1f}",
            l.status.value if hasattr(l.status, 'value') else str(l.status),
            l.telephony_provider,
            l.telephony_call_sid or "",
            (l.summary or "").replace("\n", " "),
            (l.failure_reason or "").replace("\n", " ")
        ])

    csv_data = output.getvalue()
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=callmate_history_{current_user.id}.csv"}
    )

@router.get("/history/{call_log_id}", response_model=CallLogResponse)
async def get_call_history_detail(
    call_log_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns complete details of a specific call for the Call Details modal/page."""
    res = await db.execute(
        select(CallLog)
        .options(
            selectinload(CallLog.contact),
            selectinload(CallLog.message),
            selectinload(CallLog.schedule).selectinload(CallSchedule.contact),
            selectinload(CallLog.schedule).selectinload(CallSchedule.message)
        )
        .where(CallLog.id == call_log_id, CallLog.user_id == current_user.id)
    )
    log = res.scalars().first()
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call record not found")
    return log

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
        .outerjoin(Contact, CallLog.contact_id == Contact.id)
        .options(
            selectinload(CallLog.contact),
            selectinload(CallLog.message),
            selectinload(CallLog.schedule).selectinload(CallSchedule.contact),
            selectinload(CallLog.schedule).selectinload(CallSchedule.message)
        )
        .where(CallLog.user_id == current_user.id)
    )
    if status_filter and status_filter.strip().upper() != "ALL":
        clean_status = status_filter.strip().upper()
        if clean_status in CallStatus.__members__:
            query = query.where(CallLog.status == CallStatus[clean_status])
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid call status filter: {status_filter}"
            )
    if search:
        s = f"%{search.strip()}%"
        query = query.where(or_(CallLog.recipient_phone.ilike(s), Contact.name.ilike(s)))
        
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

@router.post("/live-complete", response_model=CallLogResponse, status_code=status.HTTP_201_CREATED)
async def complete_live_call(
    call_data: LiveCallComplete,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Saves an active live telephony session to genuine database CallLog with duration,
    transcript, and automatic AI summary/action item extraction.
    """
    contact = None
    if call_data.contact_id:
        c_res = await db.execute(
            select(Contact).where(Contact.id == call_data.contact_id, Contact.user_id == current_user.id)
        )
        contact = c_res.scalars().first()

    summary = call_data.summary
    action_items = call_data.action_items
    if not summary or not action_items:
        ai_extracted = AIService.extract_summary_and_action_items(call_data.transcript)
        if not summary:
            summary = ai_extracted["summary"]
        if not action_items:
            action_items = str(ai_extracted["action_items"])

    now = datetime.now(timezone.utc)
    started_at = datetime.fromtimestamp(now.timestamp() - max(call_data.duration_seconds, 1.0), tz=timezone.utc)

    call_log = CallLog(
        user_id=current_user.id,
        contact_id=contact.id if contact else None,
        recipient_phone=call_data.recipient_phone,
        telephony_provider="live_console",
        telephony_call_sid=f"LIVE_{uuid.uuid4().hex[:20]}",
        status=call_data.status,
        duration_seconds=call_data.duration_seconds,
        transcript=call_data.transcript,
        summary=summary,
        action_items=action_items,
        started_at=started_at,
        ended_at=now
    )
    db.add(call_log)
    await db.commit()
    await db.refresh(call_log)

    await AuditService.log_action(
        db=db,
        action="LIVE_CALL_COMPLETED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CALL_LOG",
        target_id=call_log.id,
        details=f"Live call completed for {call_data.recipient_phone} ({call_data.duration_seconds:.1f}s)"
    )

    res = await db.execute(
        select(CallLog)
        .options(
            selectinload(CallLog.contact),
            selectinload(CallLog.message),
            selectinload(CallLog.schedule).selectinload(CallSchedule.contact),
            selectinload(CallLog.schedule).selectinload(CallSchedule.message)
        )
        .where(CallLog.id == call_log.id)
    )
    return res.scalars().first()


class OutboundCallRequest(BaseModel):
    contact_id: Optional[int] = None
    phone_number: Optional[str] = Field(default=None, max_length=32)
    message_id: Optional[int] = None
    custom_message: Optional[str] = Field(default=None, max_length=1000)
    language: str = "en-IN"
    voice_identifier: str = "alloy"
    confirmed: bool = Field(..., description="Must be true before placing any outbound call.")


@router.post("/outbound")
async def initiate_confirmed_outbound_call(
    payload: OutboundCallRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("outbound_call", max_requests=15, window_seconds=60)),
):
    """Place a user-confirmed immediate outbound call after ConsentRecord verification."""
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation (confirmed=true) is required to place an outbound call.",
        )

    # Check outbound call consent status
    consent_res = await db.execute(
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == current_user.id,
            ConsentRecord.consent_type == "OUTBOUND_CALL",
        )
        .order_by(ConsentRecord.id.desc())
        .limit(1)
    )
    consent = consent_res.scalars().first()
    if consent and consent.status == "REVOKED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Outbound calling consent has been revoked for this workspace.",
        )

    contact = None
    if payload.contact_id is not None:
        c_res = await db.execute(
            select(Contact).where(Contact.id == payload.contact_id, Contact.user_id == current_user.id)
        )
        contact = c_res.scalars().first()
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    to_phone = (payload.phone_number or (contact.phone if contact else "") or "").strip()
    if not to_phone:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target phone number is required.")

    msg_obj = None
    if payload.message_id is not None:
        m_res = await db.execute(
            select(Message).where(Message.id == payload.message_id, Message.user_id == current_user.id)
        )
        msg_obj = m_res.scalars().first()
        if not msg_obj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message script not found.")

    spoken_text = (payload.custom_message or (msg_obj.content if msg_obj else "") or "Hello from CallMate AI.").strip()
    result = await TelephonyService.initiate_call(
        to_phone=to_phone,
        message_text=spoken_text,
        voice_id=payload.voice_identifier,
        language=payload.language,
    )

    now = datetime.now(timezone.utc)
    call_log = CallLog(
        user_id=current_user.id,
        contact_id=contact.id if contact else None,
        message_id=msg_obj.id if msg_obj else None,
        recipient_phone=to_phone,
        telephony_provider=result.get("provider", "mock"),
        telephony_call_sid=result.get("call_sid"),
        status=CallStatus.QUEUED if result.get("success") else CallStatus.FAILED,
        failure_reason=result.get("error") if not result.get("success") else None,
        transcript=spoken_text if result.get("success") else None,
        started_at=now,
    )
    db.add(call_log)
    await db.commit()
    await db.refresh(call_log)

    await AuditService.log_action(
        db=db,
        action="OUTBOUND_CALL_INITIATED" if result.get("success") else "OUTBOUND_CALL_FAILED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CALL_LOG",
        target_id=call_log.id,
        details=f"Outbound call to {to_phone} via {call_log.telephony_provider}: {call_log.status.value}",
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=result.get("error") or "Telephony provider failed to initiate call.",
        )

    return {
        "call_log_id": call_log.id,
        "call_sid": call_log.telephony_call_sid,
        "provider": call_log.telephony_provider,
        "status": call_log.status.value,
        "recipient_phone": to_phone,
    }
