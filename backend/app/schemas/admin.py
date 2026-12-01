from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict

class AdminOverviewMetrics(BaseModel):
    total_users: int
    active_users: int
    total_schedules: int
    total_calls_completed: int
    total_calls_failed: int
    total_calls: int = 0
    success_rate_percent: float = 0.0
    system_health_status: str # 'HEALTHY', 'DEGRADED', 'MAINTENANCE'
    provider_status: str # 'CONNECTED', 'MOCK_MODE', 'DISCONNECTED'
    total_messages: int = 0
    total_transcriptions: int = 0
    total_summaries: int = 0
    
    # Matching Platform Administration (Image 2) Stat Cards
    total_roles: int = 5
    total_permissions: int = 18
    total_audit_events: int = 0
    user_growth_percent: float = 12.0
    roles_growth_percent: float = 8.0
    permissions_growth_percent: float = 16.0
    audit_growth_percent: float = 20.0
    
    roles_summary: List[Dict[str, Any]] = []
    call_volume_trend: List[Dict[str, Any]] = []
    user_signups_trend: List[Dict[str, Any]] = []
    status_distribution: List[Dict[str, Any]] = []
    recent_users: List[Dict[str, Any]] = []
    recent_activity: List[Dict[str, Any]] = []

class RoleItem(BaseModel):
    id: int
    name: str
    code: str
    description: Optional[str] = None
    is_system_role: bool = False
    user_count: int = 0

class PermissionItem(BaseModel):
    id: int
    code: str
    module: str
    name: str
    description: Optional[str] = None

class PermissionsMatrixResponse(BaseModel):
    modules: List[str]
    permissions: List[Dict[str, Any]]
    matrix: List[Dict[str, Any]]

class ServiceHealthItem(BaseModel):
    name: str
    status: str # "HEALTHY", "CONNECTED", "STANDBY", "DEGRADED"
    latency_ms: Optional[float] = None
    details: str
    last_checked: datetime

class ServiceHealthResponse(BaseModel):
    overall_status: str
    checked_at: datetime
    services: List[ServiceHealthItem]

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

class SubAdminCreate(BaseModel):
    full_name: str
    email: str
    password: str
    custom_role: str = "Sub-Admin"
    allowed_modules: List[str] = ["Dashboard", "Calls", "Users"]

class SubAdminAccessUpdate(BaseModel):
    full_name: Optional[str] = None
    custom_role: Optional[str] = None
    allowed_modules: Optional[List[str]] = None
    status: Optional[str] = None

class SubAdminItem(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    custom_role: Optional[str] = None
    status: str
    allowed_modules: List[str] = []
    created_at: datetime
    last_login_at: Optional[datetime] = None

class PermissionsMatrixUpdateRequest(BaseModel):
    matrix: List[Dict[str, Any]]

