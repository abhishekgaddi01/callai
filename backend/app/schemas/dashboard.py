from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict
from backend.app.models.call import CallStatus

class DashboardStatistics(BaseModel):
    total_contacts: int = 0
    upcoming_calls: int = 0
    completed_calls: int = 0
    failed_calls: int = 0
    total_calls: int = 0
    success_rate_percent: float = 0.0
    total_duration_minutes: float = 0.0

    model_config = ConfigDict(from_attributes=True)

class UpcomingCallItem(BaseModel):
    id: int
    contact_id: int
    contact_name: str
    contact_phone_masked: str
    message_id: Optional[int] = None
    message_title: Optional[str] = None
    message_preview: Optional[str] = None
    scheduled_time: datetime
    timezone: str
    language: str
    voice_identifier: str
    status: CallStatus
    can_cancel: bool = True

    model_config = ConfigDict(from_attributes=True)

class RecentActivityItem(BaseModel):
    id: str
    activity_type: str # 'CALL_SCHEDULED', 'CALL_COMPLETED', 'CALL_FAILED', 'CALL_CANCELLED', 'MESSAGE_CREATED', 'AUDIO_RECORDED', 'CONTACT_ADDED'
    title: str
    description: str
    timestamp: datetime
    metadata: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)

class RecentContactItem(BaseModel):
    id: int
    name: str
    phone_masked: str
    email: Optional[str] = None
    relationship_type: str
    preferred_language: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class VoiceSummary(BaseModel):
    preferred_voice: str
    preferred_language: str
    total_audio_assets: int
    has_voice_assets: bool
    available_voices_count: int = 5

    model_config = ConfigDict(from_attributes=True)

class DashboardNotificationItem(BaseModel):
    id: str
    category: str  # 'CALL' | 'SCHEDULE' | 'DELIVERY' | 'ASSISTANT'
    severity: str  # 'info' | 'success' | 'warning' | 'error'
    title: str
    message: str
    timestamp: datetime
    href: str = "/dashboard"

    model_config = ConfigDict(from_attributes=True)

class RecentConversationSummary(BaseModel):
    id: int
    title: str
    language: str
    message_count: int = 0
    last_message_preview: Optional[str] = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DashboardOverviewResponse(BaseModel):
    statistics: DashboardStatistics
    upcoming_calls: List[UpcomingCallItem]
    recent_activity: List[RecentActivityItem]
    recent_contacts: List[RecentContactItem]
    voice_summary: VoiceSummary
    notifications: List[DashboardNotificationItem] = []
    recent_conversations: List[RecentConversationSummary] = []

    model_config = ConfigDict(from_attributes=True)

