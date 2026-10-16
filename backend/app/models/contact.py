from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from backend.app.core.database import Base

class Contact(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    name = Column(String(255), nullable=False)
    phone = Column(String(32), nullable=False, index=True) # Normalized +91...
    email = Column(String(255), nullable=True)
    relationship_type = Column(String(64), default="personal", nullable=False) # personal, business, family
    notes = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="contacts")
    schedules = relationship("CallSchedule", back_populates="contact", cascade="all, delete-orphan")
    call_logs = relationship("CallLog", back_populates="contact")
