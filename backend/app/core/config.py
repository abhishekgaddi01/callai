import json
from pathlib import Path
from typing import Any, List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://127.0.0.1:8000/api/v1/auth/google/callback"
    APP_NAME: str = "CallMate AI"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    
    # Security
    SECRET_KEY: str = Field(default="callmate-ai-super-secret-development-key-32-bytes-minimum")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # CORS
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ]
    
    # Database (resolved inside backend/ when relative SQLite path is used)
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'callmate.db').as_posix()}"
    
    # Super Administrator Bootstrap
    SUPERADMIN_EMAIL: str = "abhishekgaddi@gmail.com"
    SUPERADMIN_PASSWORD: str = "Abhi@1234"
    SUPERADMIN_NAME: str = "abhishek gaddi"
    
    # AI Provider
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_ORG_ID: str = ""
    OPENAI_PROJECT_ID: str = ""
    GEMINI_API_KEY: str = ""
    DEFAULT_TTS_VOICE: str = "alloy"
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Telephony Provider
    TELEPHONY_PROVIDER: str = "mock"
    TELEPHONY_ACCOUNT_SID: str = ""
    TELEPHONY_AUTH_TOKEN: str = ""
    TELEPHONY_FROM_NUMBER: str = "+918000000000"
    TELEPHONY_WEBHOOK_SECRET: str = "development-webhook-secret-32-chars"

    # Twilio Verify v2 (SMS OTP Verification)
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_VERIFY_SERVICE_SID: str = ""

    # Email / SMTP Delivery
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "CallMate AI"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    
    # Storage (resolved inside backend/ when relative path is used)
    STORAGE_BACKEND: str = "local"
    STORAGE_DIR: str = str((BACKEND_DIR / "storage" / "audio").as_posix())

    @field_validator("OPENAI_API_KEY", "GEMINI_API_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID", mode="before")
    @classmethod
    def sanitize_api_keys(cls, value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return value.strip().strip('"').strip("'")

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> List[str]:
        if isinstance(value, str):
            trimmed = value.strip()
            if not trimmed:
                return []
            if trimmed.startswith("["):
                return json.loads(trimmed)
            return [origin.strip() for origin in trimmed.split(",") if origin.strip()]
        return value

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def resolve_sqlite_path(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            return f"sqlite+aiosqlite:///{(BACKEND_DIR / 'callmate.db').as_posix()}"
        if value.startswith("sqlite+aiosqlite:///./"):
            rel_path = value.replace("sqlite+aiosqlite:///./", "", 1)
            return f"sqlite+aiosqlite:///{(BACKEND_DIR / rel_path).as_posix()}"
        return value

    @field_validator("STORAGE_DIR", mode="before")
    @classmethod
    def resolve_storage_path(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            return str((BACKEND_DIR / "storage" / "audio").as_posix())
        if not Path(value).is_absolute():
            return str((BACKEND_DIR / value).resolve().as_posix())
        return value
    
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        extra="ignore"
    )

settings = Settings()
