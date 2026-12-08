import backend.app.models
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from fastapi.responses import JSONResponse
import logging

from backend.app.core.config import settings
from backend.app.core.database import init_db, engine
from backend.app.services.storage_service import StorageService
from backend.app.worker.scheduler import run_scheduler_loop

from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.profile import router as profile_router
from backend.app.api.v1.contacts import router as contacts_router
from backend.app.api.v1.messages import router as messages_router
from backend.app.api.v1.audio import router as audio_router
from backend.app.api.v1.calls import router as calls_router
from backend.app.api.v1.admin import router as admin_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.webhooks import router as webhooks_router
from backend.app.api.v1.dashboard import router as dashboard_router
from backend.app.api.v1.assistant import router as assistant_router
from backend.app.api.v1.memories import router as memories_router
from backend.app.api.v1.communications import router as communications_router
from backend.app.api.v1.actions import router as actions_router
from backend.app.api.v1.consent import router as consent_router
from backend.app.api.v1.automations import router as automations_router

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure DB tables exist and storage folder ready
    await init_db()
    StorageService.ensure_storage_dir()
    
    # Auto-bootstrap superadmin if not present
    try:
        from backend.scripts.bootstrap_admin import bootstrap_superadmin
        await bootstrap_superadmin()
    except Exception as e:
        logger.warning(f"Superadmin bootstrap note: {e}")
    
    # Launch background scheduler task
    scheduler_task = asyncio.create_task(run_scheduler_loop(poll_interval_seconds=15))
    try:
        yield
    finally:
        # Clean Shutdown
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass
        await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    description="CallMate AI — Production API for Personal AI Call Assistant in India",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    same_site="lax",
    https_only=settings.APP_ENV == "production"
)

@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    logger.error(f"Unhandled server error on {request.method} {request.url.path}: {exc}", exc_info=True)
    detail = (
        "Internal server error"
        if settings.APP_ENV.lower() == "production"
        else f"Backend server exception: {str(exc)}"
    )
    return JSONResponse(
        status_code=500,
        content={"detail": detail}
    )

# CORS Middleware
cors_origins = list(dict.fromkeys([*settings.BACKEND_CORS_ORIGINS, settings.FRONTEND_URL]))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"^https?://.*$" if settings.APP_ENV != "production" else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API v1 Routers
api_v1 = settings.API_V1_STR.rstrip("/")
app.include_router(auth_router, prefix=f"{api_v1}/auth", tags=["Authentication"])
app.include_router(profile_router, prefix=f"{api_v1}/profile", tags=["User Profile"])
app.include_router(dashboard_router, prefix=f"{api_v1}/dashboard", tags=["User Dashboard"])
app.include_router(contacts_router, prefix=f"{api_v1}/contacts", tags=["Contacts"])
app.include_router(contacts_router, prefix="/api/contacts", include_in_schema=False)
app.include_router(messages_router, prefix=f"{api_v1}/messages", tags=["AI Messages"])
app.include_router(audio_router, prefix=f"{api_v1}/audio", tags=["Audio & Voices"])
app.include_router(calls_router, prefix=f"{api_v1}/calls", tags=["Calls & Schedules"])
app.include_router(calls_router, prefix="/api/calls", include_in_schema=False)
app.include_router(admin_router, prefix=f"{api_v1}/admin", tags=["Administration"])
app.include_router(analytics_router, prefix=f"{api_v1}/analytics", tags=["Analytics & Reports"])
app.include_router(webhooks_router, prefix=f"{api_v1}/webhooks", tags=["Webhooks"])
app.include_router(assistant_router, prefix=f"{api_v1}/assistant", tags=["AI Assistant"])
app.include_router(memories_router, prefix=f"{api_v1}/memories", tags=["Personal AI Memory"])
app.include_router(communications_router, prefix=f"{api_v1}/communications", tags=["SMS & Email Deliveries"])
app.include_router(actions_router, prefix=f"{api_v1}/actions", tags=["Action Confirmations"])
app.include_router(consent_router, prefix=f"{api_v1}/consent", tags=["Consent Governance"])
app.include_router(automations_router, prefix=f"{api_v1}/automations", tags=["Automations"])

@app.get("/health", tags=["System Health"])
@app.get(f"{api_v1}/health", tags=["System Health"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "telephony_provider": settings.TELEPHONY_PROVIDER
    }
