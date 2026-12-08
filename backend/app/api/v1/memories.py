from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.memory import UserMemory
from backend.app.models.user import User
from backend.app.schemas.memory import (
    MemoryCreate,
    MemoryOverviewResponse,
    MemoryResponse,
    MemoryUpdate,
    UserPreferencesSummary,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.memory_service import MemoryConsentRevokedError, MemoryService

router = APIRouter()

PRIVACY_POLICY_NOTE = (
    "Only memories you explicitly review and confirm are saved here. "
    "Private call transcripts are never stored automatically into AI memory."
)


@router.get("", response_model=MemoryOverviewResponse)
async def list_memories(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return user-approved AI memories and current personal preferences."""
    revoked, _ = await MemoryService.is_consent_revoked(db, current_user.id)
    if revoked:
        memories = []
        policy_note = (
            "Personal AI Memory consent is currently REVOKED. Active memory recall and new saves are disabled until re-granted."
        )
        consent_status = "REVOKED"
    else:
        query = select(UserMemory).where(UserMemory.user_id == current_user.id, UserMemory.is_approved.is_(True))
        if category and category != "ALL":
            query = query.where(UserMemory.category == category)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            query = query.where(or_(UserMemory.title.ilike(pattern), UserMemory.content.ilike(pattern)))

        query = query.order_by(UserMemory.updated_at.desc())
        res = await db.execute(query)
        memories = res.scalars().all()
        policy_note = PRIVACY_POLICY_NOTE
        consent_status = "GRANTED"

    prefs = UserPreferencesSummary(
        preferred_language=current_user.preferred_language or "en",
        preferred_voice=current_user.preferred_voice or "alloy",
        timezone=current_user.timezone or "Asia/Kolkata",
        notification_preferences=current_user.notification_preferences
        or '{"email": true, "sms": false, "in_app": true}',
        allow_profile_sharing=bool(current_user.allow_profile_sharing),
        auto_store_transcripts=False,
    )

    return MemoryOverviewResponse(
        memories=memories,
        preferences=prefs,
        privacy_policy_note=policy_note,
        consent_status=consent_status,
    )


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Explicitly save a user-approved memory item (requires explicit_confirmation=True)."""
    if not payload.explicit_confirmation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation is required before storing an AI memory.",
        )

    try:
        item = await MemoryService.create_approved_memory(
            db=db,
            user_id=current_user.id,
            category=payload.category,
            title=payload.title,
            content=payload.content,
            language=payload.language,
            source=payload.source,
            explicit_confirmation=True,
        )
    except MemoryConsentRevokedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    await AuditService.log_action(
        db=db,
        action="AI_MEMORY_APPROVED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="USER_MEMORY",
        target_id=str(item.id),
        details=f"User explicitly saved {item.category} memory '{item.title}'",
    )
    return item


@router.post("/consent/grant")
async def grant_memory_consent(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Grant or restore AI_MEMORY ConsentRecord for the current user."""
    client_ip = request.client.host if request.client else None
    record = await MemoryService.grant_consent(
        db=db,
        user_id=current_user.id,
        phone_number=current_user.phone or "workspace",
        ip_address=client_ip,
    )
    await AuditService.log_action(
        db=db,
        action="AI_MEMORY_CONSENT_GRANTED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CONSENT_RECORD",
        target_id=str(record.id),
        details="User granted Personal AI Memory consent",
        ip_address=client_ip,
    )
    return {"status": record.status, "consent_type": record.consent_type, "id": record.id}


@router.post("/consent/revoke")
async def revoke_memory_consent(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke AI_MEMORY ConsentRecord so memories are blocked from recall and new saves."""
    client_ip = request.client.host if request.client else None
    record = await MemoryService.revoke_consent(
        db=db,
        user_id=current_user.id,
        phone_number=current_user.phone or "workspace",
        ip_address=client_ip,
    )
    await AuditService.log_action(
        db=db,
        action="AI_MEMORY_CONSENT_REVOKED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="CONSENT_RECORD",
        target_id=str(record.id),
        details="User revoked Personal AI Memory consent",
        ip_address=client_ip,
    )
    return {"status": record.status, "consent_type": record.consent_type, "id": record.id}


@router.put("/{memory_id}", response_model=MemoryResponse)
async def update_memory(
    memory_id: int,
    payload: MemoryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(UserMemory).where(UserMemory.id == memory_id, UserMemory.user_id == current_user.id)
    )
    item = res.scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")

    if payload.category is not None:
        item.category = payload.category
    if payload.title is not None:
        item.title = payload.title.strip()
    if payload.content is not None:
        item.content = payload.content.strip()
    if payload.language is not None:
        item.language = payload.language
    if payload.is_approved is not None:
        item.is_approved = payload.is_approved

    await db.commit()
    await db.refresh(item)
    return item


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(UserMemory).where(UserMemory.id == memory_id, UserMemory.user_id == current_user.id)
    )
    item = res.scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")

    await db.delete(item)
    await db.commit()

    await AuditService.log_action(
        db=db,
        action="AI_MEMORY_DELETED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="USER_MEMORY",
        target_id=str(memory_id),
        details="User deleted an approved AI memory item",
    )
    return None


@router.delete("", status_code=status.HTTP_200_OK)
async def clear_all_memories(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(UserMemory).where(UserMemory.user_id == current_user.id))
    items = res.scalars().all()
    count = len(items)
    for item in items:
        await db.delete(item)
    await db.commit()

    await AuditService.log_action(
        db=db,
        action="AI_MEMORIES_CLEARED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="USER",
        target_id=str(current_user.id),
        details=f"User cleared {count} AI memory item(s)",
    )
    return {"deleted_count": count, "message": "All AI memories cleared."}
