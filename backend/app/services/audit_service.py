from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.audit import AuditLog

class AuditService:
    @staticmethod
    async def log_action(
        db: AsyncSession,
        action: str,
        actor_id: Optional[int] = None,
        actor_email: Optional[str] = None,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        details: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Appends an immutable audit log entry."""
        entry = AuditLog(
            action=action,
            actor_id=actor_id,
            actor_email=actor_email,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            details=details,
            ip_address=ip_address
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)
        return entry
