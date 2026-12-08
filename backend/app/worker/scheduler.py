import asyncio
import logging
from datetime import datetime, timedelta, timezone
from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.call import CallLog, CallSchedule, CallStatus
from backend.app.models.consent import ConsentRecord
from backend.app.models.telephony import CallAttempt
from backend.app.services.telephony_service import TelephonyService
from backend.app.worker.automation_worker import process_due_automations, recover_stale_jobs

logger = logging.getLogger(__name__)


async def _user_revoked_outbound_call(db, user_id: int) -> bool:
    res = await db.execute(
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == user_id,
            ConsentRecord.consent_type == "OUTBOUND_CALL",
        )
        .order_by(ConsentRecord.id.desc())
        .limit(1)
    )
    rec = res.scalars().first()
    return bool(rec and rec.status == "REVOKED")


async def process_due_scheduled_calls():
    """
    Durable background cycle:
    1. Recover stale INITIATING jobs from unexpected shutdowns
    2. Evaluate confirmed recurring daily/weekly/monthly automations
    3. Dispatch confirmed due CallSchedules with consent check and retry backoff
    """
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        await recover_stale_jobs(db, stale_minutes=5, now_utc=now)
        await process_due_automations(db, now_utc=now)

        res = await db.execute(
            select(CallSchedule)
            .options(
                selectinload(CallSchedule.contact),
                selectinload(CallSchedule.message),
            )
            .where(
                CallSchedule.status == CallStatus.SCHEDULED,
                CallSchedule.scheduled_time <= now,
            )
        )
        due_calls = res.scalars().all()

        for call in due_calls:
            if await _user_revoked_outbound_call(db, call.user_id):
                call.status = CallStatus.CANCELLED
                await db.commit()
                logger.info(f"Scheduled call {call.id} cancelled due to revoked OUTBOUND_CALL consent.")
                continue

            call.status = CallStatus.INITIATING
            call.attempts_count += 1

            attempt = CallAttempt(
                schedule_id=call.id,
                attempt_number=call.attempts_count,
                telephony_provider=settings.TELEPHONY_PROVIDER or "mock",
                status="INITIATING",
                attempted_at=now,
            )
            db.add(attempt)
            await db.commit()

            message_content = (
                call.message.content
                if call.message
                else "Hello, this is CallMate AI calling with an automated message."
            )
            recipient_phone = call.contact.phone if call.contact else ""
            if not recipient_phone:
                call.status = CallStatus.FAILED
                attempt.status = "FAILED"
                attempt.error_message = "Missing target contact phone number"
                attempt.ended_at = datetime.now(timezone.utc)
                await db.commit()
                continue

            try:
                telephony_result = await TelephonyService.initiate_call(
                    to_phone=recipient_phone,
                    message_text=message_content,
                    voice_id=call.voice_identifier,
                    language=call.language or "en-IN",
                )
            except Exception as exc:
                telephony_result = {
                    "success": False,
                    "error": str(exc),
                    "provider": settings.TELEPHONY_PROVIDER or "failed",
                }

            if telephony_result.get("success"):
                call.telephony_session_id = telephony_result.get("call_sid")
                call.status = CallStatus.IN_PROGRESS
                attempt.telephony_provider = telephony_result.get("provider", "mock")
                attempt.provider_call_sid = call.telephony_session_id
                attempt.status = "IN_PROGRESS"
                logger.info(
                    f"Scheduled call {call.id} dispatched ({call.telephony_session_id}). Status: IN_PROGRESS"
                )
            else:
                attempt.status = "FAILED"
                attempt.error_message = telephony_result.get("error", "Carrier dispatch rejected")
                attempt.ended_at = datetime.now(timezone.utc)

                if call.attempts_count < call.max_attempts:
                    backoff_mins = 2 * call.attempts_count
                    call.status = CallStatus.SCHEDULED
                    call.scheduled_time = datetime.now(timezone.utc) + timedelta(minutes=backoff_mins)
                    logger.warning(
                        f"Scheduled call {call.id} dispatch attempt {call.attempts_count}/{call.max_attempts} "
                        f"failed; retrying in {backoff_mins}m"
                    )
                else:
                    call.status = CallStatus.FAILED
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
                        ended_at=datetime.now(timezone.utc),
                    )
                    db.add(call_log)
                    logger.warning(f"Scheduled call {call.id} permanently failed after {call.attempts_count} attempts.")

            await db.commit()


async def arq_run_scheduler_tick(ctx):
    """ARQ-compatible task entrypoint when running with Redis/ARQ workers."""
    await process_due_scheduled_calls()


class WorkerSettings:
    """ARQ worker configuration (`arq backend.app.worker.scheduler.WorkerSettings`)."""

    functions = [arq_run_scheduler_tick]
    cron_jobs = [cron(arq_run_scheduler_tick, second={0, 15, 30, 45})]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)


async def run_scheduler_loop(poll_interval_seconds: int = 15):
    """Continuous background loop for durable call & automation execution."""
    logger.info("CallMate AI background scheduler loop initiated.")
    while True:
        try:
            await process_due_scheduled_calls()
        except Exception as exc:
            logger.error(f"Error in scheduler execution loop: {exc}")
        await asyncio.sleep(poll_interval_seconds)
