from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


MemoryCategory = Literal["preference", "contact_note", "routine", "instruction"]
MemoryLanguage = Literal["en", "hi", "kn"]
MemorySource = Literal["manual", "assistant_confirmed"]


class MemoryCreate(BaseModel):
    category: MemoryCategory = "preference"
    title: str = Field(min_length=2, max_length=255)
    content: str = Field(min_length=2, max_length=2000)
    language: MemoryLanguage = "en"
    source: MemorySource = "manual"
    explicit_confirmation: bool = Field(
        ...,
        description="Must be true to confirm user-approved memory storage; private transcripts are never stored automatically."
    )


class MemoryUpdate(BaseModel):
    category: Optional[MemoryCategory] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    content: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    language: Optional[MemoryLanguage] = None
    is_approved: Optional[bool] = None


class MemoryResponse(BaseModel):
    id: int
    user_id: int
    category: str
    title: str
    content: str
    language: str
    source: str
    is_approved: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserPreferencesSummary(BaseModel):
    preferred_language: str
    preferred_voice: str
    timezone: str
    notification_preferences: str
    allow_profile_sharing: bool
    auto_store_transcripts: bool = False


class MemoryOverviewResponse(BaseModel):
    memories: List[MemoryResponse]
    preferences: UserPreferencesSummary
    privacy_policy_note: str
    consent_status: str = "GRANTED"
