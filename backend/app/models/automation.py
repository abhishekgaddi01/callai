from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class AutomationRule(Base):
    """Recurring daily, weekly, or monthly automation honoring user timezone and calling windows."""

    __tablename__ = "automation_rules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    message_id = Column(Integer, ForeignKey("messages.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    action_type = Column(String(16), nullable=False, default="CALL")  # CALL | SMS | EMAIL
    frequency = Column(String(16), nullable=False, default="daily")  # daily | weekly | monthly
    run_time_local = Column(String(8), nullable=False, default="09:00")  # HH:MM
    day_of_week = Column(Integer, nullable=True)  # 0=Mon..6=Sun for weekly
    day_of_month = Column(Integer, nullable=True)  # 1..31 for monthly
    timezone = Column(String(64), nullable=False, default="UTC")
    calling_window_start = Column(String(8), nullable=False, default="08:00")
    calling_window_end = Column(String(8), nullable=False, default="20:00")
    language = Column(String(16), nullable=False, default="en-IN")
    voice_identifier = Column(String(64), nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True, index=True)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    last_run_key = Column(String(64), nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    is_confirmed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="automation_rules")
    contact = relationship("Contact")
    message = relationship("Message")
