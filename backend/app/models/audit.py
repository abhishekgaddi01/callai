from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from backend.app.core.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_email = Column(String(255), nullable=True)
    
    action = Column(String(128), nullable=False, index=True) # e.g., 'USER_SUSPEND', 'ROLE_CHANGE', 'CALL_CANCEL'
    target_type = Column(String(64), nullable=True) # 'USER', 'CALL', 'CONFIG'
    target_id = Column(String(64), nullable=True)
    
    details = Column(Text, nullable=True) # JSON or text summary
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
