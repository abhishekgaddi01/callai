from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class PendingAction(Base):
    """Represents a side-effect action staged in PENDING_CONFIRMATION state."""

    __tablename__ = "pending_actions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    conversation_id = Column(
        Integer,
        ForeignKey("assistant_conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action_type = Column(String(64), nullable=False, index=True)  # outbound_call | send_sms | send_email | schedule_call | save_memory | create_automation
    status = Column(String(32), nullable=False, default="PENDING_CONFIRMATION", index=True)  # PENDING_CONFIRMATION | CONFIRMED | EXECUTED | REJECTED | FAILED | EXPIRED
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    payload_json = Column(Text, nullable=False, default="{}")
    idempotency_key = Column(String(128), nullable=True, index=True)
    result_json = Column(Text, nullable=True)
    error_detail = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    executed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="pending_actions")
    conversation = relationship("AssistantConversation")
