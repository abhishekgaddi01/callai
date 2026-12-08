from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


class CommunicationSendRequest(BaseModel):
    channel: Literal["SMS", "EMAIL"]
    contact_id: Optional[int] = None
    recipient: Optional[str] = Field(default=None, max_length=255)
    subject: Optional[str] = Field(default=None, max_length=255)
    content: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "hi", "kn"] = "en"
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    confirmed: bool = Field(
        ...,
        description="Explicit user confirmation is required before dispatching SMS or Email."
    )


class CommunicationDeliveryResponse(BaseModel):
    id: int
    user_id: int
    contact_id: Optional[int] = None
    contact_name: Optional[str] = None
    channel: str
    recipient: str
    subject: Optional[str] = None
    message_preview: str
    status: str
    provider: str
    provider_message_id: Optional[str] = None
    error_detail: Optional[str] = None
    idempotency_key: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CommunicationDeliverySummary(BaseModel):
    total: int = 0
    sent: int = 0
    logged_dev: int = 0
    failed: int = 0
    sms_count: int = 0
    email_count: int = 0
    smtp_configured: bool = False
    sms_configured: bool = False


class CommunicationDeliveryListResponse(BaseModel):
    summary: CommunicationDeliverySummary
    items: List[CommunicationDeliveryResponse]
