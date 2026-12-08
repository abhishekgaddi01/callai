import json
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, status, Header, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.security import verify_webhook_signature
from backend.app.core.config import settings
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.models.telephony import ProviderWebhookEvent
from backend.app.services.ai_service import AIService

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/telephony-callback", operation_id="telephony_provider_callback_legacy")
@router.post("/telephony/callback", operation_id="telephony_provider_callback_v1")
async def telephony_provider_callback(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Receives carrier/telephony callback events (Twilio, Exotel, or local test harness).
    Verifies HMAC webhook signature when configured.
    Persists raw webhook events in ProviderWebhookEvent table.
    Updates CallSchedule and creates/updates verified CallLog with actual duration.
    """
    body_bytes = await request.body()
    signature = request.headers.get("X-CallMate-Signature") or request.headers.get("X-Twilio-Signature")
    
    # In production with configured secret, enforce HMAC verification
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
    raw_status = (data.get("CallStatus") or data.get("status") or "completed").upper()
    duration = float(data.get("CallDuration") or data.get("duration") or 0.0)
    error_message = data.get("ErrorMessage") or data.get("error_message") or data.get("error")

    # 1. Persist raw webhook event
    webhook_event = ProviderWebhookEvent(
        provider_name=settings.TELEPHONY_PROVIDER,
        event_type=f"call.{raw_status.lower()}",
        call_sid=call_sid,
        payload_json=json.dumps(data),
        signature=signature,
        processed=False
    )
    db.add(webhook_event)
    await db.commit()

    # 2. Update matching schedule and call log
    if call_sid:
        res = await db.execute(
            select(CallSchedule)
            .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
            .where(CallSchedule.telephony_session_id == call_sid)
        )
        schedule = res.scalars().first()
        if schedule:
            now = datetime.now(timezone.utc)
            if raw_status in ["COMPLETED", "ANSWERED"]:
                schedule.status = CallStatus.COMPLETED
            elif raw_status in ["BUSY", "NO-ANSWER", "FAILED", "REJECTED"]:
                schedule.status = CallStatus.FAILED
            elif raw_status in ["CANCELED", "CANCELLED"]:
                schedule.status = CallStatus.CANCELLED
            elif raw_status in ["IN-PROGRESS", "RINGING"]:
                schedule.status = CallStatus.IN_PROGRESS

            # Update or create real CallLog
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
                    failure_reason=error_message if schedule.status == CallStatus.FAILED else None,
                    started_at=datetime.fromtimestamp(now.timestamp() - max(duration, 1.0), tz=timezone.utc),
                    ended_at=now
                )
                db.add(call_log)
            else:
                call_log.status = schedule.status
                call_log.duration_seconds = duration
                if schedule.status == CallStatus.FAILED and error_message:
                    call_log.failure_reason = error_message
                call_log.ended_at = now

            webhook_event.processed = True
            webhook_event.processing_notes = f"Updated schedule #{schedule.id} to {schedule.status.value}"
            await db.commit()
            logger.info(f"Processed carrier callback for SID {call_sid}: schedule #{schedule.id} -> {schedule.status.value}")

    return {"status": "processed", "call_sid": call_sid, "raw_status": raw_status}
