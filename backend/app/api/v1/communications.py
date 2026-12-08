import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.communication_delivery import CommunicationDelivery
from backend.app.models.consent import ConsentRecord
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
            idempotency_key=r.idempotency_key,
            retry_count=r.retry_count,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]

    return CommunicationDeliveryListResponse(summary=summary, items=items)


async def _dispatch_delivery_channel(
    channel: str,
    recipient: str,
    subject: Optional[str],
    content: str,
    preview: str,
) -> tuple[str, str, Optional[str], Optional[str]]:
    """Shared SMS/Email dispatch helper returning (status, provider, provider_message_id, error_detail)."""
    if channel == "EMAIL":
        try:
            sent_via_smtp = await CommunicationService.send_email(
                to_email=recipient,
                subject=subject or f"{settings.APP_NAME} Follow-up Message",
                text_body=content,
            )
            if sent_via_smtp:
                return "SENT", "smtp", None, None
            if settings.APP_ENV == "production":
                return "FAILED", "smtp", None, "SMTP credentials not configured in production."
            return "LOGGED_DEV", "local_log", None, None
        except Exception as exc:
            logger.warning(f"Email delivery failed to {recipient}: {exc}")
            return "FAILED", "smtp", None, str(exc)[:300]

    sid = (settings.TELEPHONY_ACCOUNT_SID or settings.TWILIO_ACCOUNT_SID or "").strip()
    token = (settings.TELEPHONY_AUTH_TOKEN or settings.TWILIO_AUTH_TOKEN or "").strip()
    from_num = (settings.TELEPHONY_FROM_NUMBER or "").strip()
    if sid and token and from_num and settings.TELEPHONY_PROVIDER.lower() == "twilio":
        try:
            from twilio.rest import Client as TwilioClient
            tw_client = TwilioClient(sid, token)
            tw_msg = tw_client.messages.create(body=content, from_=from_num, to=recipient)
            return "SENT", "twilio", getattr(tw_msg, "sid", None), None
        except Exception as exc:
            logger.warning(f"Twilio SMS delivery failed to {recipient}: {exc}")
            return "FAILED", "twilio", None, str(exc)[:300]

    if settings.APP_ENV == "production":
        return "FAILED", "twilio", None, "SMS provider credentials not configured in production."
    logger.info(f"[SMS LOGGED_DEV] To: {recipient} | {preview}")
    return "LOGGED_DEV", "local_log", None, None


@router.post("/send", response_model=CommunicationDeliveryResponse, status_code=status.HTTP_201_CREATED)
async def send_communication(
    payload: CommunicationSendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("communications_send", max_requests=25, window_seconds=60)),
):
    """
    Dispatch a user-confirmed SMS or Email message and persist its real delivery status.
    Enforces ConsentRecord, prevents duplicates by idempotency_key, and never fakes SENT.
    """
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation is required before sending SMS or Email.",
        )

    consent_type = "EMAIL_DISPATCH" if payload.channel == "EMAIL" else "SMS_DISPATCH"
    consent_res = await db.execute(
        select(ConsentRecord)
        .where(
            ConsentRecord.user_id == current_user.id,
            ConsentRecord.consent_type == consent_type,
        )
        .order_by(ConsentRecord.id.desc())
        .limit(1)
    )
    consent = consent_res.scalars().first()
    if consent and consent.status == "REVOKED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{consent_type} consent has been revoked.",
        )

    if payload.idempotency_key:
        dup_res = await db.execute(
            select(CommunicationDelivery)
            .options(selectinload(CommunicationDelivery.contact))
            .where(
                CommunicationDelivery.user_id == current_user.id,
                CommunicationDelivery.idempotency_key == payload.idempotency_key,
            )
        )
        existing_dup = dup_res.scalars().first()
        if existing_dup:
            return CommunicationDeliveryResponse(
                id=existing_dup.id,
                user_id=existing_dup.user_id,
                contact_id=existing_dup.contact_id,
                contact_name=existing_dup.contact.name if existing_dup.contact else None,
                channel=existing_dup.channel,
                recipient=existing_dup.recipient,
                subject=existing_dup.subject,
                message_preview=existing_dup.message_preview,
                status=existing_dup.status,
                provider=existing_dup.provider,
                provider_message_id=existing_dup.provider_message_id,
                error_detail=existing_dup.error_detail,
                idempotency_key=existing_dup.idempotency_key,
                retry_count=existing_dup.retry_count,
                created_at=existing_dup.created_at,
                updated_at=existing_dup.updated_at,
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

    delivery_status, provider, provider_msg_id, error_detail = await _dispatch_delivery_channel(
        channel=payload.channel,
        recipient=recipient,
        subject=subject,
        content=content,
        preview=preview,
    )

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
        idempotency_key=payload.idempotency_key,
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
        idempotency_key=record.idempotency_key,
        retry_count=record.retry_count,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.post("/deliveries/{delivery_id}/retry", response_model=CommunicationDeliveryResponse)
async def retry_communication_delivery(
    delivery_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Safely retry a FAILED or LOGGED_DEV delivery while blocking duplicate resends of SENT records."""
    res = await db.execute(
        select(CommunicationDelivery)
        .options(selectinload(CommunicationDelivery.contact))
        .where(
            CommunicationDelivery.id == delivery_id,
            CommunicationDelivery.user_id == current_user.id,
        )
    )
    record = res.scalars().first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery record not found.")

    if record.status == "SENT":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Message was already SENT; retry aborted to prevent duplicate delivery.",
        )
    if record.retry_count >= record.max_retries:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum retry attempts reached for this message.",
        )

    delivery_status, provider, provider_msg_id, error_detail = await _dispatch_delivery_channel(
        channel=record.channel,
        recipient=record.recipient,
        subject=record.subject,
        content=record.message_preview,
        preview=record.message_preview,
    )
    record.retry_count += 1
    record.status = delivery_status
    record.provider = provider
    record.provider_message_id = provider_msg_id
    record.error_detail = error_detail
    await db.commit()
    await db.refresh(record)

    await AuditService.log_action(
        db=db,
        action="COMMUNICATION_RETRY",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="COMMUNICATION_DELIVERY",
        target_id=str(record.id),
        details=f"Retry #{record.retry_count} for {record.channel} -> {record.status}",
    )

    return CommunicationDeliveryResponse(
        id=record.id,
        user_id=record.user_id,
        contact_id=record.contact_id,
        contact_name=record.contact.name if record.contact else None,
        channel=record.channel,
        recipient=record.recipient,
        subject=record.subject,
        message_preview=record.message_preview,
        status=record.status,
        provider=record.provider,
        provider_message_id=record.provider_message_id,
        error_detail=record.error_detail,
        idempotency_key=record.idempotency_key,
        retry_count=record.retry_count,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
