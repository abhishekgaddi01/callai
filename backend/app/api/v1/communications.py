import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.communication_delivery import CommunicationDelivery
from backend.app.models.contact import Contact
from backend.app.models.user import User
from backend.app.schemas.communication import (
    CommunicationDeliveryListResponse,
    CommunicationDeliveryResponse,
    CommunicationDeliverySummary,
    CommunicationSendRequest,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.communication_service import CommunicationService

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/deliveries", response_model=CommunicationDeliveryListResponse)
async def list_communication_deliveries(
    channel: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List genuine SMS and Email delivery records owned by the authenticated user."""
    query = (
        select(CommunicationDelivery)
        .options(selectinload(CommunicationDelivery.contact))
        .where(CommunicationDelivery.user_id == current_user.id)
    )
    if channel and channel.upper() in ("SMS", "EMAIL"):
        query = query.where(CommunicationDelivery.channel == channel.upper())

    query = query.order_by(CommunicationDelivery.created_at.desc()).limit(limit)
    res = await db.execute(query)
    rows = res.scalars().all()

    all_res = await db.execute(
        select(CommunicationDelivery).where(CommunicationDelivery.user_id == current_user.id)
    )
    all_rows = all_res.scalars().all()

    smtp_configured = bool((settings.SMTP_HOST or "").strip())
    sms_configured = bool(
        (settings.TELEPHONY_ACCOUNT_SID or settings.TWILIO_ACCOUNT_SID or "").strip()
        and (settings.TELEPHONY_AUTH_TOKEN or settings.TWILIO_AUTH_TOKEN or "").strip()
        and (settings.TELEPHONY_FROM_NUMBER or "").strip()
        and settings.TELEPHONY_PROVIDER.lower() == "twilio"
    )

    summary = CommunicationDeliverySummary(
        total=len(all_rows),
        sent=sum(1 for r in all_rows if r.status == "SENT"),
        logged_dev=sum(1 for r in all_rows if r.status == "LOGGED_DEV"),
        failed=sum(1 for r in all_rows if r.status == "FAILED"),
        sms_count=sum(1 for r in all_rows if r.channel == "SMS"),
        email_count=sum(1 for r in all_rows if r.channel == "EMAIL"),
        smtp_configured=smtp_configured,
        sms_configured=sms_configured,
    )

    items: List[CommunicationDeliveryResponse] = [
        CommunicationDeliveryResponse(
            id=r.id,
            user_id=r.user_id,
            contact_id=r.contact_id,
            contact_name=r.contact.name if r.contact else None,
            channel=r.channel,
            recipient=r.recipient,
            subject=r.subject,
            message_preview=r.message_preview,
            status=r.status,
            provider=r.provider,
            provider_message_id=r.provider_message_id,
            error_detail=r.error_detail,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]

    return CommunicationDeliveryListResponse(summary=summary, items=items)


@router.post("/send", response_model=CommunicationDeliveryResponse, status_code=status.HTTP_201_CREATED)
async def send_communication(
    payload: CommunicationSendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Dispatch a user-confirmed SMS or Email message and persist its real delivery status.
    Never fakes 'SENT' when SMTP or SMS carrier credentials are not configured.
    """
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation is required before sending SMS or Email.",
        )

    contact = None
    if payload.contact_id is not None:
        c_res = await db.execute(
            select(Contact).where(Contact.id == payload.contact_id, Contact.user_id == current_user.id)
        )
        contact = c_res.scalars().first()
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    recipient = (payload.recipient or "").strip()
    if not recipient and contact:
        recipient = (contact.email or "").strip() if payload.channel == "EMAIL" else (contact.phone or "").strip()

    if not recipient:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A valid recipient {'email address' if payload.channel == 'EMAIL' else 'phone number'} is required.",
        )

    if payload.channel == "EMAIL" and "@" not in recipient:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid recipient email address.")

    content = payload.content.strip()
    preview = (content[:160] + "...") if len(content) > 160 else content
    subject = (payload.subject or f"{settings.APP_NAME} Follow-up Message").strip()

    delivery_status = "LOGGED_DEV"
    provider = "local_log"
    provider_msg_id: Optional[str] = None
    error_detail: Optional[str] = None

    if payload.channel == "EMAIL":
        try:
            sent_via_smtp = await CommunicationService.send_email(
                to_email=recipient,
                subject=subject,
                text_body=content,
            )
            if sent_via_smtp:
                delivery_status = "SENT"
                provider = "smtp"
            else:
                delivery_status = "LOGGED_DEV"
                provider = "local_log"
        except Exception as exc:
            logger.warning(f"Email delivery failed to {recipient}: {exc}")
            delivery_status = "FAILED"
            provider = "smtp"
            error_detail = str(exc)[:300]
    else:
        # SMS dispatch via Twilio REST if configured; otherwise honest LOGGED_DEV
        sid = (settings.TELEPHONY_ACCOUNT_SID or settings.TWILIO_ACCOUNT_SID or "").strip()
        token = (settings.TELEPHONY_AUTH_TOKEN or settings.TWILIO_AUTH_TOKEN or "").strip()
        from_num = (settings.TELEPHONY_FROM_NUMBER or "").strip()
        if sid and token and from_num and settings.TELEPHONY_PROVIDER.lower() == "twilio":
            try:
                from twilio.rest import Client as TwilioClient
                tw_client = TwilioClient(sid, token)
                tw_msg = tw_client.messages.create(body=content, from_=from_num, to=recipient)
                delivery_status = "SENT"
                provider = "twilio"
                provider_msg_id = getattr(tw_msg, "sid", None)
            except Exception as exc:
                logger.warning(f"Twilio SMS delivery failed to {recipient}: {exc}")
                delivery_status = "FAILED"
                provider = "twilio"
                error_detail = str(exc)[:300]
        else:
            logger.info(f"[SMS LOGGED_DEV] To: {recipient} | {preview}")
            delivery_status = "LOGGED_DEV"
            provider = "local_log"

    record = CommunicationDelivery(
        user_id=current_user.id,
        contact_id=contact.id if contact else None,
        channel=payload.channel,
        recipient=recipient,
        subject=subject if payload.channel == "EMAIL" else None,
        message_preview=preview,
        status=delivery_status,
        provider=provider,
        provider_message_id=provider_msg_id,
        error_detail=error_detail,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    await AuditService.log_action(
        db=db,
        action=f"COMMUNICATION_{payload.channel}_{delivery_status}",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="COMMUNICATION_DELIVERY",
        target_id=str(record.id),
        details=f"{payload.channel} to {recipient} via {provider}: {delivery_status}",
    )

    return CommunicationDeliveryResponse(
        id=record.id,
        user_id=record.user_id,
        contact_id=record.contact_id,
        contact_name=contact.name if contact else None,
        channel=record.channel,
        recipient=record.recipient,
        subject=record.subject,
        message_preview=record.message_preview,
        status=record.status,
        provider=record.provider,
        provider_message_id=record.provider_message_id,
        error_detail=record.error_detail,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
