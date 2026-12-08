import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.api.v1.communications import _dispatch_delivery_channel
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.automation import AutomationRule
from backend.app.models.call import CallLog, CallSchedule, CallStatus
from backend.app.models.communication_delivery import CommunicationDelivery
from backend.app.models.consent import ConsentRecord
from backend.app.models.contact import Contact
from backend.app.models.pending_action import PendingAction
from backend.app.models.user import User
from backend.app.services.audit_service import AuditService
from backend.app.services.memory_service import MemoryConsentRevokedError, MemoryService
from backend.app.services.telephony_service import TelephonyService

router = APIRouter()

ACTION_CONSENT_MAP = {
    "save_memory": "AI_MEMORY",
    "outbound_call": "OUTBOUND_CALL",
    "schedule_call": "OUTBOUND_CALL",
    "send_sms": "SMS_DISPATCH",
    "send_email": "EMAIL_DISPATCH",
    "create_automation": "AUTOMATION",
}


class PendingActionResponse(BaseModel):
    id: int
    user_id: int
    conversation_id: Optional[int] = None
    action_type: str
    status: str
    title: str
    description: Optional[str] = None
    payload_json: str
    result_json: Optional[str] = None
    error_detail: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConfirmActionPayload(BaseModel):
    overrides: Optional[Dict[str, Any]] = None


async def _ensure_action_consent_not_revoked(db: AsyncSession, user_id: int, action_type: str) -> None:
    consent_type = ACTION_CONSENT_MAP.get(action_type)
    if not consent_type:
        return
    res = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user_id, ConsentRecord.consent_type == consent_type)
        .order_by(ConsentRecord.id.desc())
        .limit(1)
    )
    rec = res.scalars().first()
    if rec and rec.status == "REVOKED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot execute {action_type}: {consent_type} consent has been revoked.",
        )


async def _resolve_contact_for_user(
    db: AsyncSession,
    user_id: int,
    payload_data: Dict[str, Any],
) -> Optional[Contact]:
    if payload_data.get("contact_id"):
        res = await db.execute(
            select(Contact).where(Contact.id == int(payload_data["contact_id"]), Contact.user_id == user_id)
        )
        return res.scalars().first()
    recipient_name = (payload_data.get("recipient_name") or "").strip()
    if recipient_name:
        res = await db.execute(
            select(Contact)
            .where(Contact.user_id == user_id, Contact.name.ilike(f"%{recipient_name}%"))
            .limit(1)
        )
        return res.scalars().first()
    return None


@router.get("/pending", response_model=List[PendingActionResponse])
async def list_pending_actions(
    status_filter: Optional[str] = Query("PENDING_CONFIRMATION", alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List pending or historical confirmation-gated actions owned by the current user."""
    query = select(PendingAction).where(PendingAction.user_id == current_user.id)
    if status_filter and status_filter != "ALL":
        query = query.where(PendingAction.status == status_filter)
    res = await db.execute(query.order_by(PendingAction.created_at.desc()))
    return res.scalars().all()


@router.post("/{action_id}/confirm", response_model=PendingActionResponse)
async def confirm_and_execute_action(
    action_id: int,
    request: Request,
    body: Optional[ConfirmActionPayload] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("confirm_action", max_requests=20, window_seconds=60)),
):
    """
    Authorized confirmation endpoint.
    Executes a PENDING_CONFIRMATION action exactly once after verifying user ownership
    and active ConsentRecord status.
    """
    res = await db.execute(
        select(PendingAction).where(PendingAction.id == action_id, PendingAction.user_id == current_user.id)
    )
    action = res.scalars().first()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending action not found.")

    if action.status != "PENDING_CONFIRMATION":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action is already in status '{action.status}' and cannot be re-executed.",
        )

    now = datetime.now(timezone.utc)
    if action.expires_at and action.expires_at.replace(tzinfo=timezone.utc) < now:
        action.status = "EXPIRED"
        await db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Pending action has expired.")

    await _ensure_action_consent_not_revoked(db, current_user.id, action.action_type)

    payload_data = json.loads(action.payload_json or "{}")
    if body and body.overrides:
        payload_data.update(body.overrides)

    result_data: Dict[str, Any] = {}
    try:
        if action.action_type == "save_memory":
            try:
                mem = await MemoryService.create_approved_memory(
                    db=db,
                    user_id=current_user.id,
                    category=payload_data.get("category", "preference"),
                    title=payload_data.get("title") or action.title,
                    content=payload_data.get("content") or payload_data.get("raw_prompt") or action.title,
                    language=payload_data.get("language", "en"),
                    source="assistant_confirmed",
                    explicit_confirmation=True,
                )
                result_data = {"memory_id": mem.id, "title": mem.title}
            except MemoryConsentRevokedError as exc:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

        elif action.action_type in ("send_sms", "send_email"):
            channel = "EMAIL" if action.action_type == "send_email" else "SMS"
            contact = await _resolve_contact_for_user(db, current_user.id, payload_data)
            recipient = (
                payload_data.get("recipient")
                or (payload_data.get("email") if channel == "EMAIL" else payload_data.get("phone"))
                or (contact.email if contact and channel == "EMAIL" else (contact.phone if contact else ""))
                or ""
            ).strip()
            if not recipient:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Missing {channel} recipient.")

            content = (payload_data.get("content") or payload_data.get("raw_prompt") or action.title).strip()
            subject = (payload_data.get("subject") or f"{settings.APP_NAME} Assistant Message").strip()
            preview = (content[:160] + "...") if len(content) > 160 else content
            delivery_status, provider, provider_msg_id, error_detail = await _dispatch_delivery_channel(
                channel=channel,
                recipient=recipient,
                subject=subject,
                content=content,
                preview=preview,
            )
            delivery = CommunicationDelivery(
                user_id=current_user.id,
                contact_id=contact.id if contact else None,
                channel=channel,
                recipient=recipient,
                subject=subject if channel == "EMAIL" else None,
                message_preview=preview,
                status=delivery_status,
                provider=provider,
                provider_message_id=provider_msg_id,
                error_detail=error_detail,
                idempotency_key=f"pending_action:{action.id}",
            )
            db.add(delivery)
            await db.flush()
            result_data = {"delivery_id": delivery.id, "status": delivery_status, "provider": provider}
            if delivery_status == "FAILED":
                action.status = "FAILED"
                action.error_detail = error_detail
                action.confirmed_at = now
                action.result_json = json.dumps(result_data)
                await db.commit()
                await db.refresh(action)
                return action

        elif action.action_type == "outbound_call":
            contact = await _resolve_contact_for_user(db, current_user.id, payload_data)
            to_phone = (payload_data.get("phone") or (contact.phone if contact else "") or "").strip()
            if not to_phone:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing recipient phone number.")
            spoken = (payload_data.get("message_text") or payload_data.get("raw_prompt") or "Hello from CallMate AI.").strip()
            call_res = await TelephonyService.initiate_call(
                to_phone=to_phone,
                message_text=spoken,
                voice_id=current_user.preferred_voice or "alloy",
                language=payload_data.get("language") or current_user.preferred_language or "en-IN",
            )
            call_log = CallLog(
                user_id=current_user.id,
                contact_id=contact.id if contact else None,
                recipient_phone=to_phone,
                telephony_provider=call_res.get("provider", "mock"),
                telephony_call_sid=call_res.get("call_sid"),
                status=CallStatus.QUEUED if call_res.get("success") else CallStatus.FAILED,
                failure_reason=call_res.get("error") if not call_res.get("success") else None,
                started_at=now,
            )
            db.add(call_log)
            await db.flush()
            result_data = {"call_log_id": call_log.id, "call_sid": call_log.telephony_call_sid, "provider": call_log.telephony_provider}
            if not call_res.get("success"):
                action.status = "FAILED"
                action.error_detail = call_res.get("error")
                action.confirmed_at = now
                action.result_json = json.dumps(result_data)
                await db.commit()
                await db.refresh(action)
                return action

        elif action.action_type == "schedule_call":
            contact = await _resolve_contact_for_user(db, current_user.id, payload_data)
            if not contact:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Scheduling requires a valid contact_id or matching recipient_name.")
            scheduled_dt = now + timedelta(minutes=int(payload_data.get("delay_minutes") or 15))
            sched = CallSchedule(
                user_id=current_user.id,
                contact_id=contact.id,
                message_id=payload_data.get("message_id"),
                scheduled_time=scheduled_dt,
                language=payload_data.get("language") or "en-IN",
                voice_identifier=current_user.preferred_voice or "alloy",
                status=CallStatus.SCHEDULED,
                timezone=current_user.timezone or "Asia/Kolkata",
            )
            db.add(sched)
            await db.flush()
            result_data = {"schedule_id": sched.id, "scheduled_time": scheduled_dt.isoformat()}

        elif action.action_type == "create_automation":
            rule_id = payload_data.get("automation_rule_id")
            if rule_id:
                r_res = await db.execute(
                    select(AutomationRule).where(AutomationRule.id == int(rule_id), AutomationRule.user_id == current_user.id)
                )
                rule = r_res.scalars().first()
                if not rule:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found.")
                rule.is_confirmed = True
                rule.is_active = True
                result_data = {"automation_rule_id": rule.id, "active": True}
            else:
                result_data = {"status": "confirmed_blueprint", "payload": payload_data}

        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported action_type '{action.action_type}'.")

    except HTTPException:
        raise
    except Exception as exc:
        action.status = "FAILED"
        action.error_detail = str(exc)[:300]
        action.confirmed_at = now
        await db.commit()
        await db.refresh(action)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=action.error_detail)

    action.status = "EXECUTED"
    action.confirmed_at = now
    action.executed_at = now
    action.result_json = json.dumps(result_data)
    await db.commit()
    await db.refresh(action)

    await AuditService.log_action(
        db=db,
        action="PENDING_ACTION_CONFIRMED_EXECUTED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="PENDING_ACTION",
        target_id=str(action.id),
        details=f"Executed {action.action_type}: {action.title}",
        ip_address=request.client.host if request.client else None,
    )
    return action


@router.post("/{action_id}/reject", response_model=PendingActionResponse)
async def reject_pending_action(
    action_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel/reject a PENDING_CONFIRMATION action so it can never be executed."""
    res = await db.execute(
        select(PendingAction).where(PendingAction.id == action_id, PendingAction.user_id == current_user.id)
    )
    action = res.scalars().first()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending action not found.")
    if action.status != "PENDING_CONFIRMATION":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Action already in status '{action.status}'.")

    action.status = "REJECTED"
    await db.commit()
    await db.refresh(action)

    await AuditService.log_action(
        db=db,
        action="PENDING_ACTION_REJECTED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="PENDING_ACTION",
        target_id=str(action.id),
        details=f"Rejected {action.action_type}: {action.title}",
        ip_address=request.client.host if request.client else None,
    )
    return action
