from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime
from uuid import UUID


class AttendanceCheckIn(BaseModel):
    """Attendance check-in request (multipart form data fields)."""
    session_id: UUID = Field(..., description="Session ID to check in to")
    latitude: float = Field(..., ge=-90, le=90, description="GPS latitude")
    longitude: float = Field(..., ge=-180, le=180, description="GPS longitude")
    gps_accuracy_meters: float = Field(..., ge=0, description="GPS accuracy in meters")
    # photo: UploadFile handled separately in route


class AttendanceCheckInResponse(BaseModel):
    """Attendance check-in response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    session_id: UUID
    check_in_time: datetime
    distance_meters: float
    gps_accuracy_meters: float
    final_status: str
    flag_reason: Optional[str] = None


class AttendanceHistoryItem(BaseModel):
    """Attendance history item for member."""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID = Field(..., description="Attendance record ID, used to check out or request emergency leave")
    session_id: UUID
    session_title: str
    check_in_time: datetime
    check_out_time: Optional[datetime] = None
    checked_out: bool = False
    final_status: str


class AttendanceCheckOut(BaseModel):
    """Attendance check-out request."""
    attendance_id: UUID = Field(..., description="Attendance record ID")
    latitude: float = Field(..., ge=-90, le=90, description="GPS latitude at check-out")
    longitude: float = Field(..., ge=-180, le=180, description="GPS longitude at check-out")
    accuracy: float = Field(..., ge=0, description="GPS accuracy in meters")
    captured_at: Optional[datetime] = Field(None, description="Client device timestamp")


class AttendanceCheckOutResponse(BaseModel):
    """Attendance check-out response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    session_id: UUID
    member_id: UUID
    check_in_time: datetime
    check_out_time: Optional[datetime]
    attendance_duration_minutes: Optional[int]
    outside_duration_minutes: Optional[int]
    final_status: str
    checked_out: bool


class CurrentSessionResponse(BaseModel):
    """Response for the current active session (member-only)."""
    model_config = ConfigDict(from_attributes=True)
    
    session_id: UUID = Field(..., description="Session ID of the active check-in")
    session_title: str = Field(..., description="Session title for display")
