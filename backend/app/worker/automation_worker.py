import calendar
import logging
from datetime import datetime, time, timedelta, timezone
from typing import Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.automation import AutomationRule
from backend.app.models.call import CallLog, CallSchedule, CallStatus
from backend.app.models.communication_delivery import CommunicationDelivery
from backend.app.models.consent import ConsentRecord
from backend.app.services.communication_service import CommunicationService
from backend.app.core.config import settings

logger = logging.getLogger(__name__)


_WINDOWS_TZ_FALLBACKS = {
    "UTC": timezone.utc,
    "Etc/UTC": timezone.utc,
    "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30), name="IST"),
    "Asia/Calcutta": timezone(timedelta(hours=5, minutes=30), name="IST"),
    "America/New_York": timezone(timedelta(hours=-5), name="EST"),
    "America/Los_Angeles": timezone(timedelta(hours=-8), name="PST"),
    "Europe/London": timezone.utc,
    "Asia/Dubai": timezone(timedelta(hours=4), name="GST"),
    "Asia/Singapore": timezone(timedelta(hours=8), name="SGT"),
}


def resolve_timezone(tz_name: str, strict: bool = False):
    """Resolve an IANA timezone with safe fallback when OS lacks tzdata."""
    name = (tz_name or "UTC").strip()
    try:
        return ZoneInfo(name)
    except Exception:
        if name in _WINDOWS_TZ_FALLBACKS:
            return _WINDOWS_TZ_FALLBACKS[name]
        if strict:
            raise ValueError(f"Invalid IANA timezone: {name}")
        return timezone.utc


def _safe_zone(tz_name: str):
    return resolve_timezone(tz_name, strict=False)


def _parse_hhmm(value: str, fallback: str = "09:00") -> Tuple[int, int]:
    raw = (value or fallback).strip()
    try:
        parts = raw.split(":")
        h = max(0, min(23, int(parts[0])))
        m = max(0, min(59, int(parts[1])))
        return h, m
    except Exception:
        parts = fallback.split(":")
        return int(parts[0]), int(parts[1])


def is_within_calling_window(rule: AutomationRule, at_utc: Optional[datetime] = None) -> Tuple[bool, str]:
    """Check whether at_utc falls inside the rule's local calling window."""
    now_utc = at_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    local_dt = now_utc.astimezone(_safe_zone(rule.timezone))
    sh, sm = _parse_hhmm(rule.calling_window_start, "08:00")
    eh, em = _parse_hhmm(rule.calling_window_end, "20:00")

    current_min = local_dt.hour * 60 + local_dt.minute
    start_min = sh * 60 + sm
    end_min = eh * 60 + em

    if start_min <= end_min:
        allowed = start_min <= current_min <= end_min
    else:
        # Overnight window e.g. 22:00 - 06:00
        allowed = current_min >= start_min or current_min <= end_min
    return allowed, local_dt.strftime("%H:%M")


def next_calling_window_open_utc(rule: AutomationRule, after_utc: Optional[datetime] = None) -> datetime:
    """Compute next UTC timestamp when calling window opens in rule's timezone."""
    base_utc = after_utc or datetime.now(timezone.utc)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=timezone.utc)
    tz = _safe_zone(rule.timezone)
    local_dt = base_utc.astimezone(tz)
    sh, sm = _parse_hhmm(rule.calling_window_start, "08:00")
    candidate = local_dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
    if candidate <= local_dt:
        candidate = candidate + timedelta(days=1)
    return candidate.astimezone(timezone.utc)


def compute_next_run_at(rule: AutomationRule, after_utc: Optional[datetime] = None) -> datetime:
    """
    Compute the next UTC trigger datetime for daily, weekly, or monthly rules
    using the user's configured IANA timezone.
    """
    base_utc = after_utc or datetime.now(timezone.utc)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=timezone.utc)
    tz = _safe_zone(rule.timezone)
    local_now = base_utc.astimezone(tz)
    rh, rm = _parse_hhmm(rule.run_time_local, "09:00")
    target_time = time(hour=rh, minute=rm)

    freq = (rule.frequency or "daily").lower()
    if freq == "weekly":
        target_wd = rule.day_of_week if rule.day_of_week is not None else local_now.weekday()
        days_ahead = (target_wd - local_now.weekday()) % 7
        candidate_date = local_now.date() + timedelta(days=days_ahead)
        candidate_local = datetime.combine(candidate_date, target_time, tzinfo=tz)
        if candidate_local <= local_now:
            candidate_local = candidate_local + timedelta(days=7)
    elif freq == "monthly":
        desired_day = rule.day_of_month or local_now.day
        year = local_now.year
        month = local_now.month
        max_day = calendar.monthrange(year, month)[1]
        candidate_local = datetime(year, month, min(desired_day, max_day), rh, rm, tzinfo=tz)
        if candidate_local <= local_now:
            if month == 12:
                year += 1
                month = 1
            else:
                month += 1
            max_day = calendar.monthrange(year, month)[1]
            candidate_local = datetime(year, month, min(desired_day, max_day), rh, rm, tzinfo=tz)
    else:
        # daily
        candidate_local = datetime.combine(local_now.date(), target_time, tzinfo=tz)
        if candidate_local <= local_now:
            candidate_local = candidate_local + timedelta(days=1)

    return candidate_local.astimezone(timezone.utc)


def build_run_idempotency_key(rule_id: int, scheduled_dt: datetime) -> str:
    utc_dt = scheduled_dt.astimezone(timezone.utc) if scheduled_dt.tzinfo else scheduled_dt.replace(tzinfo=timezone.utc)
    return f"auto:{rule_id}:{utc_dt.strftime('%Y-%m-%dT%H:%M')}"


async def _has_revoked_automation_consent(db: AsyncSession, user_id: int, action_type: str) -> bool:
    channel_consent = {
        "CALL": "OUTBOUND_CALL",
        "SMS": "SMS_DISPATCH",
        "EMAIL": "EMAIL_DISPATCH",
    }.get(action_type, "AUTOMATION")

    for ctype in ("AUTOMATION", channel_consent):
        res = await db.execute(
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.consent_type == ctype)
            .order_by(ConsentRecord.id.desc())
            .limit(1)
        )
        rec = res.scalars().first()
        if rec and rec.status == "REVOKED":
            return True
    return False


async def process_due_automations(db: AsyncSession, now_utc: Optional[datetime] = None) -> int:
    """
    Evaluate confirmed active AutomationRules whose next_run_at <= now_utc.
    Enforces timezone calling windows, revoked ConsentRecord checks, and idempotency keys.
    Returns count of rules executed.
    """
    current_utc = now_utc or datetime.now(timezone.utc)
    if current_utc.tzinfo is None:
        current_utc = current_utc.replace(tzinfo=timezone.utc)

    res = await db.execute(
        select(AutomationRule)
        .options(selectinload(AutomationRule.contact), selectinload(AutomationRule.message))
        .where(
            AutomationRule.is_active.is_(True),
            AutomationRule.is_confirmed.is_(True),
            AutomationRule.next_run_at.is_not(None),
            AutomationRule.next_run_at <= current_utc,
        )
    )
    due_rules = res.scalars().all()
    executed = 0

    for rule in due_rules:
        scheduled_slot = rule.next_run_at or current_utc
        run_key = build_run_idempotency_key(rule.id, scheduled_slot)

        # Duplicate execution guard
        if rule.last_run_key == run_key:
            rule.next_run_at = compute_next_run_at(rule, after_utc=current_utc)
            continue

        # Consent guard
        if await _has_revoked_automation_consent(db, rule.user_id, rule.action_type):
            logger.info(f"Automation rule #{rule.id} skipped: consent revoked for user #{rule.user_id}")
            rule.is_active = False
            continue

        # Calling window guard (applies especially to CALL & SMS)
        if rule.action_type in ("CALL", "SMS"):
            allowed, local_hhmm = is_within_calling_window(rule, at_utc=current_utc)
            if not allowed:
                logger.info(
                    f"Automation rule #{rule.id} deferred: local time {local_hhmm} ({rule.timezone}) "
                    f"outside calling window {rule.calling_window_start}-{rule.calling_window_end}"
                )
                rule.next_run_at = next_calling_window_open_utc(rule, after_utc=current_utc)
                continue

        if rule.action_type == "CALL" and rule.contact_id:
            sched = CallSchedule(
                user_id=rule.user_id,
                contact_id=rule.contact_id,
                message_id=rule.message_id,
                scheduled_time=current_utc,
                language=rule.language or "en-IN",
                voice_identifier=rule.voice_identifier or "alloy",
                status=CallStatus.SCHEDULED,
                timezone=rule.timezone or "Asia/Kolkata",
            )
            db.add(sched)
        elif rule.action_type == "EMAIL" and rule.contact and rule.contact.email:
            content = rule.message.content if rule.message else f"Scheduled reminder: {rule.title}"
            status_label = "LOGGED_DEV"
            provider = "local_log"
            err = None
            try:
                if await CommunicationService.send_email(rule.contact.email, rule.title, content):
                    status_label = "SENT"
                    provider = "smtp"
                elif settings.APP_ENV == "production":
                    status_label = "FAILED"
                    provider = "smtp"
                    err = "SMTP not configured"
            except Exception as exc:
                status_label = "FAILED"
                provider = "smtp"
                err = str(exc)[:240]
            db.add(
                CommunicationDelivery(
                    user_id=rule.user_id,
                    contact_id=rule.contact_id,
                    channel="EMAIL",
                    recipient=rule.contact.email,
                    subject=rule.title,
                    message_preview=content[:160],
                    status=status_label,
                    provider=provider,
                    error_detail=err,
                    idempotency_key=run_key,
                )
            )
        elif rule.action_type == "SMS" and rule.contact and rule.contact.phone:
            content = rule.message.content if rule.message else f"Scheduled reminder: {rule.title}"
            db.add(
                CommunicationDelivery(
                    user_id=rule.user_id,
                    contact_id=rule.contact_id,
                    channel="SMS",
                    recipient=rule.contact.phone,
                    message_preview=content[:160],
                    status="FAILED" if settings.APP_ENV == "production" else "LOGGED_DEV",
                    provider="local_log",
                    idempotency_key=run_key,
                )
            )

        rule.last_run_at = current_utc
        rule.last_run_key = run_key
        rule.next_run_at = compute_next_run_at(rule, after_utc=current_utc)
        executed += 1

    if due_rules:
        await db.commit()
    return executed


async def recover_stale_jobs(
    db: AsyncSession,
    stale_minutes: int = 5,
    now_utc: Optional[datetime] = None,
) -> int:
    """
    Recover CallSchedules stuck in INITIATING longer than `stale_minutes`
    (e.g., due to process restart/crash), safely re-queuing or marking FAILED.
    """
    current_utc = now_utc or datetime.now(timezone.utc)
    if current_utc.tzinfo is None:
        current_utc = current_utc.replace(tzinfo=timezone.utc)
    cutoff = current_utc - timedelta(minutes=stale_minutes)

    res = await db.execute(
        select(CallSchedule)
        .options(selectinload(CallSchedule.contact))
        .where(
            CallSchedule.status == CallStatus.INITIATING,
            CallSchedule.updated_at <= cutoff,
        )
    )
    stale = res.scalars().all()
    recovered = 0
    for sched in stale:
        if sched.attempts_count < sched.max_attempts:
            sched.status = CallStatus.SCHEDULED
            sched.scheduled_time = current_utc + timedelta(minutes=1)
        else:
            sched.status = CallStatus.FAILED
            db.add(
                CallLog(
                    user_id=sched.user_id,
                    schedule_id=sched.id,
                    contact_id=sched.contact_id,
                    message_id=sched.message_id,
                    recipient_phone=sched.contact.phone if sched.contact else "Unknown",
                    telephony_provider="recovery",
                    status=CallStatus.FAILED,
                    failure_reason="Call execution timed out during worker outage after max attempts.",
                    started_at=sched.scheduled_time,
                    ended_at=current_utc,
                )
            )
        recovered += 1

    if stale:
        await db.commit()
    return recovered
