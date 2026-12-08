import json
from datetime import datetime, timezone
from typing import List, Literal, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.automation import AutomationRule
from backend.app.models.consent import ConsentRecord
from backend.app.models.contact import Contact
from backend.app.models.message import Message
from backend.app.models.pending_action import PendingAction
from backend.app.models.user import User
from backend.app.services.audit_service import AuditService
from backend.app.worker.automation_worker import compute_next_run_at, resolve_timezone

router = APIRouter()


class AutomationCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    action_type: Literal["CALL", "SMS", "EMAIL"] = "CALL"
    frequency: Literal["daily", "weekly", "monthly"] = "daily"
    run_time_local: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    day_of_month: Optional[int] = Field(default=None, ge=1, le=31)
    timezone: Optional[str] = Field(default=None, max_length=64)
    calling_window_start: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    calling_window_end: str = Field(default="20:00", pattern=r"^\d{2}:\d{2}$")
    contact_id: Optional[int] = None
    message_id: Optional[int] = None
    language: str = "en-IN"
    voice_identifier: Optional[str] = "alloy"
    confirmed: bool = False


class AutomationRuleResponse(BaseModel):
    id: int
    user_id: int
    contact_id: Optional[int] = None
    message_id: Optional[int] = None
    title: str
    action_type: str
    frequency: str
    run_time_local: str
    day_of_week: Optional[int] = None
    day_of_month: Optional[int] = None
    timezone: str
    calling_window_start: str
    calling_window_end: str
    language: str
    next_run_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    is_active: bool
    is_confirmed: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AutomationCreateResponse(BaseModel):
    rule: AutomationRuleResponse
    pending_action_id: Optional[int] = None
    status: str


@router.get("", response_model=List[AutomationRuleResponse])
async def list_automations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List recurring automations owned by the current user."""
    res = await db.execute(
        select(AutomationRule)
        .where(AutomationRule.user_id == current_user.id)
        .order_by(AutomationRule.created_at.desc())
    )
    return res.scalars().all()


@router.post("", response_model=AutomationCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_automation(
    payload: AutomationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a recurring daily/weekly/monthly automation rule.
    If confirmed=False, creates it inactive with a PENDING_CONFIRMATION PendingAction.
    """
    tz_name = payload.timezone or current_user.timezone or "Asia/Kolkata"
    try:
        resolve_timezone(tz_name, strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    consent_res = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == current_user.id, ConsentRecord.consent_type == "AUTOMATION")
        .order_by(ConsentRecord.id.desc())
        .limit(1)
    )
    consent = consent_res.scalars().first()
    if consent and consent.status == "REVOKED":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="AUTOMATION consent has been revoked.")

    if payload.contact_id is not None:
        c_res = await db.execute(
            select(Contact).where(Contact.id == payload.contact_id, Contact.user_id == current_user.id)
        )
        if not c_res.scalars().first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    if payload.message_id is not None:
        m_res = await db.execute(
            select(Message).where(Message.id == payload.message_id, Message.user_id == current_user.id)
        )
        if not m_res.scalars().first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message script not found.")

    rule = AutomationRule(
        user_id=current_user.id,
        contact_id=payload.contact_id,
        message_id=payload.message_id,
        title=payload.title.strip(),
        action_type=payload.action_type,
        frequency=payload.frequency,
        run_time_local=payload.run_time_local,
        day_of_week=payload.day_of_week,
        day_of_month=payload.day_of_month,
        timezone=tz_name,
        calling_window_start=payload.calling_window_start,
        calling_window_end=payload.calling_window_end,
        language=payload.language,
        voice_identifier=payload.voice_identifier,
        is_confirmed=payload.confirmed,
        is_active=payload.confirmed,
    )
    rule.next_run_at = compute_next_run_at(rule, after_utc=datetime.now(timezone.utc))
    db.add(rule)
    await db.flush()

    pending_id = None
    if not payload.confirmed:
        pending = PendingAction(
            user_id=current_user.id,
            action_type="create_automation",
            status="PENDING_CONFIRMATION",
            title=f"Activate {payload.frequency} automation: {rule.title}",
            description=f"{payload.action_type} at {payload.run_time_local} ({tz_name})",
            payload_json=json.dumps({"automation_rule_id": rule.id}),
        )
        db.add(pending)
        await db.flush()
        pending_id = pending.id

    await db.commit()
    await db.refresh(rule)

    await AuditService.log_action(
        db=db,
        action="AUTOMATION_CREATED" if payload.confirmed else "AUTOMATION_STAGED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="AUTOMATION_RULE",
        target_id=str(rule.id),
        details=f"{payload.frequency} {payload.action_type} ({tz_name}), confirmed={payload.confirmed}",
    )

    return AutomationCreateResponse(
        rule=rule,
        pending_action_id=pending_id,
        status="ACTIVE" if payload.confirmed else "PENDING_CONFIRMATION",
    )


@router.post("/{rule_id}/toggle", response_model=AutomationRuleResponse)
async def toggle_automation(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AutomationRule).where(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
    )
    rule = res.scalars().first()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found.")
    if not rule.is_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirm the associated PendingAction before activating this automation.",
        )
    rule.is_active = not rule.is_active
    await db.commit()
    await db.refresh(rule)
    return rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_automation(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AutomationRule).where(AutomationRule.id == rule_id, AutomationRule.user_id == current_user.id)
    )
    rule = res.scalars().first()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found.")
    await db.delete(rule)
    await db.commit()
    return None
