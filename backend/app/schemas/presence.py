from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class PresenceLocationCreate(BaseModel):
    """Presence location update request."""
    attendance_id: UUID = Field(..., description="Attendance record ID")
    latitude: float = Field(..., ge=-90, le=90, description="Current latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Current longitude")
    accuracy: float = Field(..., ge=0, description="GPS accuracy in meters")
    provider: str = Field(..., description="Location provider (gps/network)")
    captured_at: Optional[str] = Field(None, description="Client device timestamp (ISO 8601)")


class PresenceLocationData(BaseModel):
    """Presence location response data."""
    status: str = Field(..., description="Current presence status")
    inside_boundary: bool = Field(..., description="Whether currently inside boundary")


class PresenceLocationResponse(BaseModel):
    """Presence location update response."""
    success: bool = True
    message: str = "Location received."
    data: PresenceLocationData


class PresenceEventRead(BaseModel):
    """Single presence event."""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    attendance_id: UUID
    user_name: Optional[str] = None
    event_type: str
    latitude: float
    longitude: float
    accuracy: Optional[float]
    provider: Optional[str]
    captured_at: Optional[datetime]
    recorded_at: datetime
    inside_boundary: bool
    status: Optional[str]


class PresenceTimelineResponse(BaseModel):
    """Complete presence timeline for an attendance record."""
    attendance_id: UUID
    member_id: UUID
    session_id: UUID
    events: List[PresenceEventRead]
    current_status: Optional[str]
    last_update: Optional[datetime]


class PresenceListResponse(BaseModel):
    """List of presence sessions with filters."""
    total: int
    results: List[PresenceTimelineResponse]
