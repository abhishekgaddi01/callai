import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.core.config import settings
from backend.app.core.database import init_db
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

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure DB tables exist and storage folder ready
    await init_db()
    StorageService.ensure_storage_dir()
    
    # Launch background scheduler task
    scheduler_task = asyncio.create_task(run_scheduler_loop(poll_interval_seconds=15))
    yield
    # Shutdown
    scheduler_task.cancel()

app = FastAPI(
    title=settings.APP_NAME,
    description="CallMate AI — Production API for Personal AI Call Assistant in India",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API v1 Routers
api_v1 = f"{settings.API_V1_STR}"
app.include_router(auth_router, prefix=f"{api_v1}/auth", tags=["Authentication"])
app.include_router(profile_router, prefix=f"{api_v1}/profile", tags=["User Profile"])
app.include_router(contacts_router, prefix=f"{api_v1}/contacts", tags=["Contacts"])
app.include_router(messages_router, prefix=f"{api_v1}/messages", tags=["AI Messages"])
app.include_router(audio_router, prefix=f"{api_v1}/audio", tags=["Audio & Voices"])
app.include_router(calls_router, prefix=f"{api_v1}/calls", tags=["Calls & Schedules"])
app.include_router(admin_router, prefix=f"{api_v1}/admin", tags=["Administration"])
app.include_router(analytics_router, prefix=f"{api_v1}/analytics", tags=["Analytics & Reports"])
app.include_router(webhooks_router, prefix=f"{api_v1}/webhooks", tags=["Webhooks"])

@app.get("/health", tags=["System Health"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "telephony_provider": settings.TELEPHONY_PROVIDER
    }
