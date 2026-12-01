import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.call import CallSchedule, CallLog, CallStatus
from backend.app.models.telephony import CallAttempt
from backend.app.services.telephony_service import TelephonyService

logger = logging.getLogger(__name__)

async def process_due_scheduled_calls():
    """
    Scans for scheduled calls whose scheduled_time <= now and status == SCHEDULED.
    Transitions them to INITIATING -> IN_PROGRESS / FAILED.
    CRITICAL: A scheduled call is NOT automatically completed. It remains IN_PROGRESS
    until genuine provider callback confirms completion or failure.
    """
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(CallSchedule)
            .options(
                selectinload(CallSchedule.contact),
                selectinload(CallSchedule.message)
            )
            .where(
                CallSchedule.status == CallStatus.SCHEDULED,
                CallSchedule.scheduled_time <= now
            )
        )
        due_calls = res.scalars().all()
        
        for call in due_calls:
            call.status = CallStatus.INITIATING
            call.attempts_count += 1
            
            attempt = CallAttempt(
                schedule_id=call.id,
                attempt_number=call.attempts_count,
                telephony_provider="mock",
                status="INITIATING",
                attempted_at=now
            )
            db.add(attempt)
            await db.commit()
            
            # Prepare message content
            message_content = (
                call.message.content 
                if call.message 
                else "Hello, this is CallMate AI calling with an automated message."
            )
            
            recipient_phone = call.contact.phone if call.contact else "+918000000000"
            recipient_name = call.contact.name if call.contact else "Recipient"
            
            # Dispatch via telephony adapter
            try:
                telephony_result = await TelephonyService.initiate_call(
                    to_phone=recipient_phone,
                    message_text=message_content,
                    voice_id=call.voice_identifier
                )
            except Exception as e:
                telephony_result = {
                    "success": False,
                    "error": str(e),
                    "provider": "failed"
                }

            if telephony_result.get("success"):
                call.telephony_session_id = telephony_result.get("call_sid")
                call.status = CallStatus.IN_PROGRESS
                attempt.telephony_provider = telephony_result.get("provider", "mock")
                attempt.provider_call_sid = call.telephony_session_id
                attempt.status = "IN_PROGRESS"
                logger.info(f"Scheduled call {call.id} dispatched to carrier ({call.telephony_session_id}). Status: IN_PROGRESS")
            else:
                call.status = CallStatus.FAILED
                attempt.status = "FAILED"
                attempt.error_message = telephony_result.get("error", "Carrier dispatch rejected")
                attempt.ended_at = datetime.now(timezone.utc)
                
                # Log failed attempt into CallLog
                call_log = CallLog(
                    user_id=call.user_id,
                    schedule_id=call.id,
                    contact_id=call.contact_id,
                    message_id=call.message_id,
                    recipient_phone=recipient_phone,
                    telephony_provider=telephony_result.get("provider", "mock"),
                    telephony_call_sid=call.telephony_session_id or f"FAIL_{call.id}",
                    status=CallStatus.FAILED,
                    duration_seconds=0.0,
                    failure_reason=attempt.error_message,
                    started_at=now,
                    ended_at=datetime.now(timezone.utc)
                )
                db.add(call_log)
                logger.warning(f"Scheduled call {call.id} failed dispatch: {attempt.error_message}")

            await db.commit()

async def run_scheduler_loop(poll_interval_seconds: int = 15):
    """Continuous background loop for durable call task execution."""
    logger.info("CallMate AI background scheduler loop initiated.")
    while True:
        try:
            await process_due_scheduled_calls()
        except Exception as e:
            logger.error(f"Error in scheduler execution loop: {e}")
        await asyncio.sleep(poll_interval_seconds)
