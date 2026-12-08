from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


AssistantLanguage = Literal["en", "hi", "kn"]


class SuggestedMemoryCandidate(BaseModel):
    category: Literal["preference", "contact_note", "routine", "instruction"] = "preference"
    title: str
    content: str
    language: AssistantLanguage = "en"


class PendingActionSummary(BaseModel):
    id: int
    action_type: str
    status: str
    title: str
    description: Optional[str] = None
    requires_confirmation: bool = True

    model_config = ConfigDict(from_attributes=True)


class AssistantActionLink(BaseModel):
    label: str
    href: str


class AssistantConversationCreate(BaseModel):
    title: Optional[str] = Field(default="New Assistant Chat", max_length=255)
    language: AssistantLanguage = "en"


class AssistantChatRequest(BaseModel):
    conversation_id: Optional[int] = None
    message: str = Field(min_length=1, max_length=4000)
    language: AssistantLanguage = "en"
    voice_mode: bool = False
    voice_used: Optional[str] = Field(default=None, max_length=64)


class AssistantMessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: Literal["user", "assistant"]
    content: str
    language: str
    voice_used: Optional[str] = None
    response_status: str = "completed"
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssistantConversationResponse(BaseModel):
    id: int
    title: str
    language: str
    message_count: int = 0
    last_message_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssistantChatResponse(BaseModel):
    conversation_id: int
    conversation_title: str
    user_message: AssistantMessageResponse
    assistant_message: AssistantMessageResponse
    response_status: str = "completed"
    suggested_memory: Optional[SuggestedMemoryCandidate] = None
    suggested_actions: List[AssistantActionLink] = Field(default_factory=list)
    detected_intent: Optional[str] = None
    detected_language: Optional[str] = None
    provider_used: Optional[str] = None
    pending_action: Optional[PendingActionSummary] = None
