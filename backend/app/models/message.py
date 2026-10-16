from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from backend.app.core.database import Base

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    language = Column(String(10), default="en", nullable=False) # 'en', 'hi', 'kn'
    tone = Column(String(50), default="polite", nullable=False) # polite, formal, friendly, urgent
    
    is_ai_generated = Column(Boolean, default=False, nullable=False)
    is_approved_by_user = Column(Boolean, default=True, nullable=False)
    original_prompt = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="messages")
    schedules = relationship("CallSchedule", back_populates="message")
    call_logs = relationship("CallLog", back_populates="message")
