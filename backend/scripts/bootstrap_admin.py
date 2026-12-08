import asyncio
from datetime import datetime, timezone
from sqlalchemy import select
from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.core.config import settings
from backend.app.core.security import get_password_hash
from backend.app.models.user import User, UserRole, UserStatus
from backend.app.services.rbac_service import RBACService

import json

async def bootstrap_superadmin():
    await init_db()
    async with AsyncSessionLocal() as db:
        await RBACService.seed_defaults(db)
        target_email = settings.SUPERADMIN_EMAIL.lower()
        res = await db.execute(
            select(User).where(User.email == target_email)
        )
        existing = res.scalars().first()
        full_modules = json.dumps(["Dashboard", "Calls", "Users", "Settings", "Reports", "Audit Logs", "Roles"])
        
        if existing:
            existing.role = UserRole.SUPERADMIN
            existing.hashed_password = get_password_hash(settings.SUPERADMIN_PASSWORD)
            existing.status = UserStatus.ACTIVE
            existing.is_verified = True
            existing.email_verified = True
            existing.full_name = settings.SUPERADMIN_NAME or existing.full_name
            existing.custom_role = "Primary Super Admin (Master Access)"
            existing.allowed_modules = full_modules
            await db.commit()
            print(f"Updated existing user to 1 Main Admin (SUPERADMIN): {existing.email}")
        else:
            phone_res = await db.execute(
                select(User.id).where(User.phone == "+919999999999")
            )
            default_phone = None if phone_res.scalar() else "+919999999999"
            superadmin = User(
                email=target_email,
                hashed_password=get_password_hash(settings.SUPERADMIN_PASSWORD),
                full_name=settings.SUPERADMIN_NAME,
                phone=default_phone,
                role=UserRole.SUPERADMIN,
                status=UserStatus.ACTIVE,
                is_verified=True,
                email_verified=True,
                preferred_language="en",
                custom_role="Primary Super Admin (Master Access)",
                allowed_modules=full_modules,
                created_at=datetime.now(timezone.utc),
                last_login_at=datetime.now(timezone.utc)
            )
            db.add(superadmin)
            await db.commit()
            print(f"Successfully bootstrapped 1 Main Admin (SUPERADMIN): {superadmin.email}")
            
        # Ensure any legacy admin account is demoted to normal ADMIN so only 1 Main Admin exists
        legacy_res = await db.execute(
            select(User).where(User.email == "admin@callmate.ai")
        )
        legacy = legacy_res.scalars().first()
        if legacy and legacy.email != target_email:
            legacy.role = UserRole.ADMIN
            legacy.custom_role = "Sub-Admin (Operations)"
            legacy.allowed_modules = json.dumps(["Dashboard", "Calls", "Users"])
            await db.commit()
            print(f"Demoted legacy admin to Sub-Admin: {legacy.email}")

if __name__ == "__main__":
    asyncio.run(bootstrap_superadmin())
