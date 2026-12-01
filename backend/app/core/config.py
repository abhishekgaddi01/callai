import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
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
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./callmate.db"
    
    # Super Administrator Bootstrap
    SUPERADMIN_EMAIL: str = "abhishekpatrot30@gmail.com"
    SUPERADMIN_PASSWORD: str = "Abhi@1234"
    SUPERADMIN_NAME: str = "Abhishek Patrot"
    
    # AI Provider
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = ""
    DEFAULT_TTS_VOICE: str = "alloy"
    
    # Telephony Provider
    TELEPHONY_PROVIDER: str = "mock"
    TELEPHONY_ACCOUNT_SID: str = ""
    TELEPHONY_AUTH_TOKEN: str = ""
    TELEPHONY_FROM_NUMBER: str = "+918000000000"
    TELEPHONY_WEBHOOK_SECRET: str = "development-webhook-secret-32-chars"
    
    # Storage
    STORAGE_BACKEND: str = "local"
    STORAGE_DIR: str = "./storage/audio"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()
