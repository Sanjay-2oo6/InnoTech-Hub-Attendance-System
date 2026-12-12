"""Notification model for user-facing notifications with persistent read state."""
from sqlalchemy import Column, String, DateTime, Text, Enum as SQLEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
import enum

from app.core.database import Base


class NotificationStatus(str, enum.Enum):
    """Notification read status."""
    UNREAD = "UNREAD"
    READ = "READ"


class NotificationType(str, enum.Enum):
    """Notification event types per schema documentation."""
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"
    LEFT_BOUNDARY = "LEFT_BOUNDARY"
    RETURNED = "RETURNED"
    EMERGENCY_CREATED = "EMERGENCY_CREATED"
    EMERGENCY_APPROVED = "EMERGENCY_APPROVED"
    EMERGENCY_REJECTED = "EMERGENCY_REJECTED"
    EMERGENCY_CANCELLED = "EMERGENCY_CANCELLED"
    BLOCK_APPLIED = "BLOCK_APPLIED"
    BLOCK_REMOVED = "BLOCK_REMOVED"
    ACTIVITY_ASSIGNED = "ACTIVITY_ASSIGNED"
    ACTIVITY_COMPLETED = "ACTIVITY_COMPLETED"
    SYSTEM = "SYSTEM"
    ADMIN = "ADMIN"


class Notification(Base):
    """
    Notification model for user-facing notifications.
    
    Per schema documentation: Notifications inform users about attendance events,
    presence monitoring updates, emergency ticket decisions, volunteer block actions,
    administrative announcements, and other important system activities.
    
    Notifications remain available for historical reference even after they have been read.
    
    Read state is tracked using:
    - read_at = NULL → status is UNREAD
    - read_at = timestamp → status is READ
    """
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), 
                     nullable=False, index=True)
    event_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="SET NULL"), 
                      nullable=True, index=True)
    attendance_id = Column(UUID(as_uuid=True), ForeignKey("attendance_records.id", ondelete="SET NULL"), 
                          nullable=True)
    
    type = Column(SQLEnum(NotificationType, name="notification_type"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    
    status = Column(SQLEnum(NotificationStatus, name="notification_status"), nullable=False, 
                   default=NotificationStatus.UNREAD, index=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), 
                       nullable=False, index=True)

    def __repr__(self):
        return f"<Notification {self.id}: user={self.user_id} type={self.type} status={self.status}>"
