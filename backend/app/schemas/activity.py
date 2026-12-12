"""Activity schemas for request/response validation."""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import date, datetime
from uuid import UUID


class ActivityCreate(BaseModel):
    """Create activity request."""
    session_id: Optional[UUID] = None
    title: str = Field(..., min_length=1, max_length=255, description="Activity title")
    description: Optional[str] = Field(None, description="Activity description")
    category: str = Field(..., min_length=1, max_length=100, description="Activity category")
    priority: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$", description="Activity priority")
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = Field(None, ge=0, le=10000)
    instructions: Optional[str] = None


class ActivityUpdate(BaseModel):
    """
    Update activity request (all fields optional).
    
    Schedule, hours and instructions may be sent as null to clear them.
    """
    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Activity title")
    description: Optional[str] = Field(None, description="Activity description")
    category: Optional[str] = Field(None, min_length=1, max_length=100, description="Activity category")
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$", description="Activity priority")
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = Field(None, ge=0, le=10000)
    instructions: Optional[str] = None


class ActivityCancel(BaseModel):
    """Cancel activity request."""
    reason: str = Field("", max_length=2000, description="Why the activity is cancelled")


class ActivityRead(BaseModel):
    """Activity response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    session_id: Optional[UUID]
    session_title: Optional[str] = None  # Session name for display
    title: str
    description: Optional[str]
    category: str
    priority: str
    status: str
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = None
    instructions: Optional[str] = None
    created_by: UUID
    created_by_name: Optional[str] = None  # Creator's name for display
    cancelled_by: Optional[UUID]
    cancelled_reason: Optional[str]
    cancelled_at: Optional[datetime]
    archived_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    assignment_count: int = 0  # Count of assignments for this activity
