from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict

class AudioAssetResponse(BaseModel):
    id: int
    user_id: int
    title: str
    file_path: str
    file_size_bytes: int
    duration_seconds: float
    mime_type: str
    voice_identifier: Optional[str] = None
    is_synthetic_ai: bool
    is_user_recording: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class VoiceOptionResponse(BaseModel):
    id: str
    name: str
    gender: str
    language: str
    description: str
    preview_url: Optional[str] = None
