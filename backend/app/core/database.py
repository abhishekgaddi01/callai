from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from backend.app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

Base = declarative_base()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that provides a transactional database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def init_db() -> None:
    """Create tables if they don't exist, and ensure updated columns exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        try:
            from sqlalchemy import text
            if "sqlite" in settings.DATABASE_URL:
                res = await conn.execute(text("PRAGMA table_info(contacts)"))
                cols = [row[1] for row in res.fetchall()]
                if cols and "organization" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN organization VARCHAR(255)"))
                if cols and "preferred_language" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN preferred_language VARCHAR(10) DEFAULT 'en'"))
                if cols and "country_calling_code" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN country_calling_code VARCHAR(10) DEFAULT '+91'"))
                if cols and "first_name" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN first_name VARCHAR(128)"))
                if cols and "last_name" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN last_name VARCHAR(128)"))
                if cols and "company" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN company VARCHAR(255)"))
                if cols and "country" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN country VARCHAR(100) DEFAULT 'India'"))
                if cols and "street_address" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN street_address TEXT"))
                if cols and "city" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN city VARCHAR(100)"))
                if cols and "zip_code" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN zip_code VARCHAR(20)"))
                if cols and "private_contact" not in cols:
                    await conn.execute(text("ALTER TABLE contacts ADD COLUMN private_contact BOOLEAN DEFAULT 0"))

                res_u = await conn.execute(text("PRAGMA table_info(users)"))
                u_cols = [row[1] for row in res_u.fetchall()]
                if u_cols and "allow_profile_sharing" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN allow_profile_sharing BOOLEAN DEFAULT 0"))
                if u_cols and "email_verified" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN DEFAULT 0"))
                if u_cols and "phone_verified" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN phone_verified BOOLEAN DEFAULT 0"))
                if u_cols and "onboarding_completed" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN onboarding_completed BOOLEAN DEFAULT 0"))
                if u_cols and "preferred_voice" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN preferred_voice VARCHAR(64) DEFAULT 'alloy'"))
                if u_cols and "custom_role" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN custom_role VARCHAR(64)"))
                if u_cols and "allowed_modules" not in u_cols:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN allowed_modules TEXT"))

                res_cs = await conn.execute(text("PRAGMA table_info(call_schedules)"))
                cs_cols = [row[1] for row in res_cs.fetchall()]
                if cs_cols:
                    if "attempts_count" not in cs_cols:
                        await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN attempts_count INTEGER DEFAULT 0"))
                    if "max_attempts" not in cs_cols:
                        await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN max_attempts INTEGER DEFAULT 3"))
                    if "telephony_session_id" not in cs_cols:
                        await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN telephony_session_id VARCHAR(128)"))
                    if "rescheduled_from_id" not in cs_cols:
                        await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN rescheduled_from_id INTEGER REFERENCES call_schedules(id)"))

                res_cl = await conn.execute(text("PRAGMA table_info(call_logs)"))
                cl_cols = [row[1] for row in res_cl.fetchall()]
                if cl_cols:
                    if "recipient_phone" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN recipient_phone VARCHAR(32) DEFAULT ''"))
                    if "telephony_provider" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN telephony_provider VARCHAR(64) DEFAULT 'mock'"))
                    if "telephony_call_sid" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN telephony_call_sid VARCHAR(128)"))
                    if "duration_seconds" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN duration_seconds FLOAT DEFAULT 0.0"))
                    if "failure_reason" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN failure_reason TEXT"))
                    if "transcript" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN transcript TEXT"))
                    if "summary" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN summary TEXT"))
                    if "action_items" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN action_items TEXT"))
                    if "started_at" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN started_at TIMESTAMP"))
                    if "ended_at" not in cl_cols:
                        await conn.execute(text("ALTER TABLE call_logs ADD COLUMN ended_at TIMESTAMP"))

                res_cd = await conn.execute(text("PRAGMA table_info(communication_deliveries)"))
                cd_cols = [row[1] for row in res_cd.fetchall()]
                if cd_cols:
                    if "idempotency_key" not in cd_cols:
                        await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN idempotency_key VARCHAR(128)"))
                    if "retry_count" not in cd_cols:
                        await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0"))
                    if "max_retries" not in cd_cols:
                        await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN max_retries INTEGER NOT NULL DEFAULT 3"))
            else:
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS organization VARCHAR(255)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS preferred_language VARCHAR(10) DEFAULT 'en'"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS country_calling_code VARCHAR(10) DEFAULT '+91'"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS first_name VARCHAR(128)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS last_name VARCHAR(128)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS company VARCHAR(255)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS country VARCHAR(100) DEFAULT 'India'"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS street_address TEXT"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS city VARCHAR(100)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS zip_code VARCHAR(20)"))
                await conn.execute(text("ALTER TABLE contacts ADD COLUMN IF NOT EXISTS private_contact BOOLEAN DEFAULT FALSE"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS allow_profile_sharing BOOLEAN DEFAULT FALSE"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN DEFAULT FALSE"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN DEFAULT FALSE"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN DEFAULT FALSE"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS preferred_voice VARCHAR(64) DEFAULT 'alloy'"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS custom_role VARCHAR(64)"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS allowed_modules TEXT"))

                await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN IF NOT EXISTS attempts_count INTEGER DEFAULT 0"))
                await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN IF NOT EXISTS max_attempts INTEGER DEFAULT 3"))
                await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN IF NOT EXISTS telephony_session_id VARCHAR(128)"))
                await conn.execute(text("ALTER TABLE call_schedules ADD COLUMN IF NOT EXISTS rescheduled_from_id INTEGER"))

                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS recipient_phone VARCHAR(32) DEFAULT ''"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS telephony_provider VARCHAR(64) DEFAULT 'mock'"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS telephony_call_sid VARCHAR(128)"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS duration_seconds FLOAT DEFAULT 0.0"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS failure_reason TEXT"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS transcript TEXT"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS summary TEXT"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS action_items TEXT"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS started_at TIMESTAMP WITH TIME ZONE"))
                await conn.execute(text("ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS ended_at TIMESTAMP WITH TIME ZONE"))
                await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128)"))
                await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0"))
                await conn.execute(text("ALTER TABLE communication_deliveries ADD COLUMN IF NOT EXISTS max_retries INTEGER NOT NULL DEFAULT 3"))
        except Exception:
            pass

