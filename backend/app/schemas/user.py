from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from backend.app.models.user import UserRole, UserStatus

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    role: UserRole
    status: UserStatus
    is_verified: bool
    preferred_language: str
    timezone: str
    created_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = None
    preferred_language: Optional[str] = Field(None, pattern="^(en|hi|kn)$")
    timezone: Optional[str] = None

class AdminUserUpdate(BaseModel):
    full_name: Optional[str] = None
    status: Optional[UserStatus] = None
    role: Optional[UserRole] = None

class StatusChangeRequest(BaseModel):
    status: UserStatus
    reason: Optional[str] = None

class RoleChangeRequest(BaseModel):
    role: UserRole
