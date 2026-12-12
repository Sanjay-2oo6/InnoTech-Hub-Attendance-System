"""Activity model for work item management."""

from sqlalchemy import Column, Date, Float, String, Text, Enum as SQLEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.types import DateTime
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


class ActivityStatus(str, enum.Enum):
    """Activity status enum."""
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    CANCELLED = "CANCELLED"
    ARCHIVED = "ARCHIVED"


class ActivityPriority(str, enum.Enum):
    """Activity priority enum."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Activity(Base):
    """Activity model for work items assigned to volunteers."""
    
    __tablename__ = "activities"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=False)
    priority = Column(
        SQLEnum(ActivityPriority, name="activity_priority"),
        nullable=False
    )
    status = Column(
        SQLEnum(ActivityStatus, name="activity_status"),
        nullable=False,
        default=ActivityStatus.DRAFT
    )
    start_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)
    estimated_hours = Column(Float, nullable=True)
    instructions = Column(Text, nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    cancelled_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    cancelled_reason = Column(Text, nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    archived_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    session = relationship("Session", back_populates="activities", foreign_keys=[session_id])
    creator = relationship("User", foreign_keys=[created_by])
    canceller = relationship("User", foreign_keys=[cancelled_by])
    assignments = relationship("ActivityAssignment", foreign_keys="[ActivityAssignment.activity_id]", back_populates="activity")
    
    def __repr__(self):
        return f"<Activity(id={self.id}, title={self.title}, status={self.status})>"
