from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from backend.app.models.call import CallStatus
from backend.app.schemas.contact import ContactResponse
from backend.app.schemas.message import MessageResponse

class CallScheduleCreate(BaseModel):
    contact_id: int
    message_id: Optional[int] = None
    audio_asset_id: Optional[int] = None
    scheduled_time: datetime
    timezone: str = Field(default="Asia/Kolkata")
    language: str = Field(default="en", pattern="^(en|hi|kn)$")
    voice_identifier: str = Field(default="alloy")

class CallScheduleUpdate(BaseModel):
    scheduled_time: Optional[datetime] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    voice_identifier: Optional[str] = None
    status: Optional[CallStatus] = None

class CallScheduleResponse(BaseModel):
    id: int
    user_id: int
    contact_id: int
    message_id: Optional[int] = None
    audio_asset_id: Optional[int] = None
    scheduled_time: datetime
    timezone: str
    status: CallStatus
    language: str
    voice_identifier: str
    attempts_count: int
    created_at: datetime
    contact: Optional[ContactResponse] = None
    message: Optional[MessageResponse] = None

    model_config = ConfigDict(from_attributes=True)

class CallLogResponse(BaseModel):
    id: int
    user_id: int
    schedule_id: Optional[int] = None
    contact_id: Optional[int] = None
    message_id: Optional[int] = None
    recipient_phone: str
    telephony_provider: str
    status: CallStatus
    duration_seconds: float
    failure_reason: Optional[str] = None
    transcript: Optional[str] = None
    summary: Optional[str] = None
    action_items: Optional[str] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    created_at: datetime
    contact: Optional[ContactResponse] = None

    model_config = ConfigDict(from_attributes=True)

class CallMetricsResponse(BaseModel):
    total_calls: int
    completed_calls: int
    failed_calls: int
    scheduled_pending: int
    success_rate_percent: float
    total_duration_minutes: float

class WebhookCallback(BaseModel):
    CallSid: str
    CallStatus: str
    Duration: Optional[float] = 0.0
    ErrorMessage: Optional[str] = None
