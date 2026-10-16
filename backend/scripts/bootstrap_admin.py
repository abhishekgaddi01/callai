import asyncio
from datetime import datetime, timezone
from sqlalchemy import select
from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.core.config import settings
from backend.app.core.security import get_password_hash
from backend.app.models.user import User, UserRole, UserStatus

async def bootstrap_superadmin():
    await init_db()
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(User).where(User.email == settings.SUPERADMIN_EMAIL.lower())
        )
        existing = res.scalars().first()
        if existing:
            print(f"Super Administrator already exists: {existing.email} (Role: {existing.role.value})")
            return
        
        superadmin = User(
            email=settings.SUPERADMIN_EMAIL.lower(),
            hashed_password=get_password_hash(settings.SUPERADMIN_PASSWORD),
            full_name=settings.SUPERADMIN_NAME,
            phone="+919999999999",
            role=UserRole.SUPERADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
            preferred_language="en",
            created_at=datetime.now(timezone.utc),
            last_login_at=datetime.now(timezone.utc)
        )
        db.add(superadmin)
        await db.commit()
        print(f"Successfully bootstrapped Super Administrator: {superadmin.email}")

if __name__ == "__main__":
    asyncio.run(bootstrap_superadmin())
