from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict

class AdminOverviewMetrics(BaseModel):
    total_users: int
    active_users: int
    total_schedules: int
    total_calls_completed: int
    total_calls_failed: int
    system_health_status: str # 'HEALTHY', 'DEGRADED', 'MAINTENANCE'
    provider_status: str # 'CONNECTED', 'MOCK_MODE', 'DISCONNECTED'

class AuditLogResponse(BaseModel):
    id: int
    actor_id: Optional[int] = None
    actor_email: Optional[str] = None
    action: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class SystemSettingResponse(BaseModel):
    key: str
    value: str
    description: Optional[str] = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class SystemSettingUpdate(BaseModel):
    value: str
    description: Optional[str] = None
