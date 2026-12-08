from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.consent import ConsentRecord
from backend.app.models.memory import UserMemory


class MemoryConsentRevokedError(Exception):
    """Raised when a user has explicitly revoked AI_MEMORY consent."""


class MemoryService:
    """
    Tenant-isolated Personal AI Memory service.
    Stores only user-approved information and enforces ConsentRecord status.
    """

    @staticmethod
    async def get_latest_memory_consent(
        db: AsyncSession,
        user_id: int,
    ) -> Optional[ConsentRecord]:
        res = await db.execute(
            select(ConsentRecord)
            .where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.consent_type == "AI_MEMORY",
            )
            .order_by(ConsentRecord.id.desc())
            .limit(1)
        )
        return res.scalars().first()

    @classmethod
    async def is_consent_revoked(cls, db: AsyncSession, user_id: int) -> Tuple[bool, Optional[ConsentRecord]]:
        latest = await cls.get_latest_memory_consent(db, user_id)
        if latest and latest.status in ("REVOKED", "EXPIRED"):
            return True, latest
        return False, latest

    @classmethod
    async def grant_consent(
        cls,
        db: AsyncSession,
        user_id: int,
        phone_number: Optional[str] = None,
        channel: str = "UI_TOGGLE",
        ip_address: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> ConsentRecord:
        record = ConsentRecord(
            user_id=user_id,
            phone_number=(phone_number or "workspace").strip(),
            consent_type="AI_MEMORY",
            status="GRANTED",
            consent_channel=channel,
            ip_address=ip_address,
            proof_notes=notes or "User granted Personal AI Memory consent.",
            granted_at=datetime.now(timezone.utc),
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    @classmethod
    async def revoke_consent(
        cls,
        db: AsyncSession,
        user_id: int,
        phone_number: Optional[str] = None,
        channel: str = "UI_TOGGLE",
        ip_address: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> ConsentRecord:
        record = ConsentRecord(
            user_id=user_id,
            phone_number=(phone_number or "workspace").strip(),
            consent_type="AI_MEMORY",
            status="REVOKED",
            consent_channel=channel,
            ip_address=ip_address,
            proof_notes=notes or "User revoked Personal AI Memory consent.",
            granted_at=datetime.now(timezone.utc),
            revoked_at=datetime.now(timezone.utc),
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    @classmethod
    async def list_memories(
        cls,
        db: AsyncSession,
        user_id: int,
        approved_only: bool = True,
    ) -> Tuple[List[UserMemory], bool]:
        revoked, _ = await cls.is_consent_revoked(db, user_id)
        if revoked:
            return [], True

        query = select(UserMemory).where(UserMemory.user_id == user_id)
        if approved_only:
            query = query.where(UserMemory.is_approved.is_(True))
        res = await db.execute(query.order_by(UserMemory.updated_at.desc()))
        return list(res.scalars().all()), False

    @classmethod
    async def create_approved_memory(
        cls,
        db: AsyncSession,
        user_id: int,
        category: str,
        title: str,
        content: str,
        language: str = "en",
        source: str = "assistant_chat",
        explicit_confirmation: bool = False,
    ) -> UserMemory:
        if not explicit_confirmation:
            raise ValueError("Memories can only be saved with explicit_confirmation=true.")

        revoked, _ = await cls.is_consent_revoked(db, user_id)
        if revoked:
            raise MemoryConsentRevokedError("Personal AI Memory consent has been revoked.")

        memory = UserMemory(
            user_id=user_id,
            category=category,
            title=title.strip(),
            content=content.strip(),
            language=language,
            source=source,
            is_approved=True,
        )
        db.add(memory)
        await db.commit()
        await db.refresh(memory)
        return memory
