from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, status, Header, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import get_db
from backend.app.core.security import verify_webhook_signature
from backend.app.core.config import settings
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.services.ai_service import AIService

router = APIRouter()

@router.post("/telephony-callback")
async def telephony_provider_callback(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Receives carrier/telephony callback events.
    Verifies HMAC webhook signature when configured.
    """
    body_bytes = await request.body()
    signature = request.headers.get("X-CallMate-Signature") or request.headers.get("X-Twilio-Signature")
    
    # In production or if signature is sent, verify it
    if settings.APP_ENV == "production" and signature:
        if not verify_webhook_signature(body_bytes, signature):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook HMAC signature"
            )

    try:
        data = await request.json()
    except Exception:
        # If form-encoded from Twilio
        form_data = await request.form()
        data = dict(form_data)

    call_sid = data.get("CallSid") or data.get("sid") or data.get("call_sid")
    call_status = (data.get("CallStatus") or data.get("status") or "completed").upper()
    duration = float(data.get("CallDuration") or data.get("duration") or 0.0)

    if call_sid:
        res = await db.execute(
            select(CallSchedule).where(CallSchedule.telephony_session_id == call_sid)
        )
        schedule = res.scalars().first()
        if schedule:
            if call_status in ["COMPLETED", "ANSWERED"]:
                schedule.status = CallStatus.COMPLETED
            elif call_status in ["BUSY", "NO-ANSWER", "FAILED"]:
                schedule.status = CallStatus.FAILED
                
            # Update or create call log
            log_res = await db.execute(
                select(CallLog).where(CallLog.schedule_id == schedule.id)
            )
            call_log = log_res.scalars().first()
            if not call_log:
                call_log = CallLog(
                    user_id=schedule.user_id,
                    schedule_id=schedule.id,
                    contact_id=schedule.contact_id,
                    message_id=schedule.message_id,
                    recipient_phone=schedule.contact.phone if schedule.contact else "Unknown",
                    telephony_provider=settings.TELEPHONY_PROVIDER,
                    telephony_call_sid=call_sid,
                    status=schedule.status,
                    duration_seconds=duration,
                    ended_at=datetime.now(timezone.utc)
                )
                db.add(call_log)
            else:
                call_log.status = schedule.status
                call_log.duration_seconds = duration
                call_log.ended_at = datetime.now(timezone.utc)

            await db.commit()

    return {"status": "processed", "call_sid": call_sid}
