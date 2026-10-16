import re
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict

def normalize_indian_phone(phone: str) -> str:
    cleaned = re.sub(r"[^\d+]", "", phone.strip())
    if cleaned.startswith("+91") and len(cleaned) == 13:
        return cleaned
    elif cleaned.startswith("91") and len(cleaned) == 12:
        return "+" + cleaned
    elif cleaned.startswith("0") and len(cleaned) == 11:
        return "+91" + cleaned[1:]
    elif len(cleaned) == 10 and cleaned.isdigit():
        return "+91" + cleaned
    elif cleaned.startswith("+"):
        return cleaned
    else:
        raise ValueError("Invalid phone number format. Provide a valid 10-digit mobile number or E.164 format.")

class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    phone: str
    email: Optional[str] = None
    relationship_type: str = Field(default="personal", max_length=64)
    notes: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_indian_phone(v)

class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    phone: Optional[str] = None
    email: Optional[str] = None
    relationship_type: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return normalize_indian_phone(v)
        return v

class ContactResponse(BaseModel):
    id: int
    user_id: int
    name: str
    phone: str
    email: Optional[str] = None
    relationship_type: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
