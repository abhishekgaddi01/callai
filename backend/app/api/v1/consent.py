from datetime import datetime, timezone
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.consent import ConsentRecord
from backend.app.models.contact import Contact
from backend.app.models.user import User
from backend.app.services.audit_service import AuditService

router = APIRouter()

ConsentTypeLiteral = Literal["AI_MEMORY", "OUTBOUND_CALL", "SMS_DISPATCH", "EMAIL_DISPATCH", "AUTOMATION"]


class ConsentGrantRequest(BaseModel):
    consent_type: ConsentTypeLiteral
    contact_id: Optional[int] = None
    phone_number: Optional[str] = Field(default=None, max_length=32)
    consent_channel: str = Field(default="WEB_APP", max_length=64)
    proof_notes: Optional[str] = Field(default=None, max_length=500)


class ConsentRecordResponse(BaseModel):
    id: int
    user_id: int
    contact_id: Optional[int] = None
    phone_number: Optional[str] = None
    consent_type: str
    status: str
    consent_channel: Optional[str] = None
    proof_notes: Optional[str] = None
    granted_at: datetime
    revoked_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=List[ConsentRecordResponse])
async def list_consent_records(
    consent_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List ConsentRecord entries owned by the authenticated user."""
    query = select(ConsentRecord).where(ConsentRecord.user_id == current_user.id)
    if consent_type:
        query = query.where(ConsentRecord.consent_type == consent_type)
    res = await db.execute(query.order_by(ConsentRecord.id.desc()))
    return res.scalars().all()


@router.post("", response_model=ConsentRecordResponse, status_code=status.HTTP_201_CREATED)
async def grant_consent_record(
    payload: ConsentGrantRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a GRANTED ConsentRecord with caller IP and audit entry."""
    contact = None
    if payload.contact_id is not None:
        c_res = await db.execute(
            select(Contact).where(Contact.id == payload.contact_id, Contact.user_id == current_user.id)
        )
        contact = c_res.scalars().first()
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    ip_addr = request.client.host if request.client else None
    effective_phone = (
        payload.phone_number
        or (contact.phone if contact else None)
        or current_user.phone
        or "workspace"
    ).strip()
    record = ConsentRecord(
        user_id=current_user.id,
        contact_id=payload.contact_id,
        phone_number=effective_phone,
        consent_type=payload.consent_type,
        status="GRANTED",
        consent_channel=payload.consent_channel,
        ip_address=ip_addr,
        proof_notes=payload.proof_notes or f"User granted {payload.consent_type} consent.",
        granted_at=datetime.now(timezone.utc),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    await AuditService.log_action(
        db=db,
        action="CONSENT_GRANTED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CONSENT_RECORD",
        target_id=str(record.id),
        details=f"Granted {record.consent_type}",
        ip_address=ip_addr,
    )
    return record


@router.post("/{consent_id}/revoke", response_model=ConsentRecordResponse)
async def revoke_consent_record(
    consent_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke an owned ConsentRecord immediately."""
    res = await db.execute(
        select(ConsentRecord).where(ConsentRecord.id == consent_id, ConsentRecord.user_id == current_user.id)
    )
    record = res.scalars().first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found.")

    record.status = "REVOKED"
    record.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(record)

    await AuditService.log_action(
        db=db,
        action="CONSENT_REVOKED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CONSENT_RECORD",
        target_id=str(record.id),
        details=f"Revoked {record.consent_type}",
        ip_address=request.client.host if request.client else None,
    )
    return record
