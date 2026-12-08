from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class CommunicationDelivery(Base):
    """Tracks genuine SMS and email delivery attempts owned by a user."""

    __tablename__ = "communication_deliveries"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    channel = Column(String(16), nullable=False, index=True)  # 'SMS' | 'EMAIL'
    recipient = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=True)
    message_preview = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="QUEUED", index=True)  # QUEUED | SENT | LOGGED_DEV | FAILED
    provider = Column(String(64), nullable=False, default="local_log")
    provider_message_id = Column(String(128), nullable=True)
    error_detail = Column(Text, nullable=True)
    idempotency_key = Column(String(128), nullable=True, index=True)
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=3)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="communication_deliveries")
    contact = relationship("Contact")
