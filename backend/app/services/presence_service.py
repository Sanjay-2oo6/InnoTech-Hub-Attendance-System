"""Presence service - record and track presence events."""

from uuid import UUID
from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from fastapi import HTTPException

from app.models.presence_event import PresenceEvent, PresenceEventType, PresenceStatus
from app.models.attendance import AttendanceRecord
from app.models.session import Session
from app.services import boundary_service


async def record_presence_event(
    db: AsyncSession,
    attendance_id: UUID,
    event_type: str,
    lat: float,
    lng: float,
    accuracy: float,
    provider: str,
    captured_at: Optional[datetime],
    inside_boundary: bool,
    status: str
) -> PresenceEvent:
    """Record a presence event."""
    
    event = PresenceEvent(
        attendance_id=attendance_id,
        event_type=PresenceEventType[event_type],
        latitude=lat,
        longitude=lng,
        accuracy=accuracy,
        provider=provider,
        captured_at=captured_at,
        inside_boundary=inside_boundary,
        status=PresenceStatus[status] if status else None
    )
    
    db.add(event)
    await db.commit()
    await db.refresh(event)
    
    return event


async def submit_location_update(
    attendance_id: UUID,
    lat: float,
    lng: float,
    accuracy: float,
    provider: str,
    captured_at: Optional[str],
    member_id: UUID,
    db: AsyncSession
) -> dict:
    """
    Submit location update and determine status.
    
    A member may only report a location for their own attendance, and only
    until they check out.
    
    Raises:
        404: Attendance not found, or it belongs to another member
        409: Already checked out
    """
    
    # Parse captured_at if provided
    captured_datetime = None
    if captured_at:
        try:
            captured_datetime = datetime.fromisoformat(captured_at.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            # If parsing fails, use current time
            captured_datetime = datetime.utcnow()
    
    # Get attendance record and session
    result = await db.execute(
        select(AttendanceRecord).where(AttendanceRecord.id == attendance_id)
    )
    attendance = result.scalar_one_or_none()
    
    # Someone else's record gets the same answer as a missing one, so this
    # endpoint does not confirm which attendance ids exist.
    if not attendance or attendance.member_id != member_id:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Attendance record not found"})
    
    if attendance.checked_out:
        raise HTTPException(409, detail={"code": "ALREADY_CHECKED_OUT", "message": "You have already checked out of this session"})
    
    # Get session
    result = await db.execute(
        select(Session).where(Session.id == attendance.session_id)
    )
    session = result.scalar_one_or_none()
    
    # Check if inside boundary
    if session.boundary_type.value == "GEOJSON":
        inside = boundary_service.point_in_geojson(lat, lng, session.geojson)
    else:
        inside = boundary_service.point_in_captured_points(lat, lng, session.captured_points)
    
    # Determine status
    if inside:
        status = PresenceStatus.ACTIVE
        event_type = PresenceEventType.LOCATION_UPDATE
    else:
        status = PresenceStatus.OUTSIDE
        event_type = PresenceEventType.LEFT
    
    # Record event
    await record_presence_event(
        db=db,
        attendance_id=attendance_id,
        event_type=event_type.value,
        lat=lat,
        lng=lng,
        accuracy=accuracy,
        provider=provider,
        captured_at=captured_datetime,
        inside_boundary=inside,
        status=status.value
    )
    
    return {
        "status": status.value,
        "inside_boundary": inside
    }


async def get_presence_timeline(attendance_id: UUID, db: AsyncSession) -> List[PresenceEvent]:
    """Get presence timeline for an attendance record."""
    result = await db.execute(
        select(PresenceEvent).where(PresenceEvent.attendance_id == attendance_id).order_by(PresenceEvent.recorded_at)
    )
    return result.scalars().all()


async def list_presence_events(
    session_id: Optional[UUID],
    member_id: Optional[UUID],
    db: AsyncSession
) -> List[PresenceEvent]:
    """
    List presence events with optional filters.
    
    Args:
        session_id: Filter by session (event_id in frontend terminology)
        member_id: Filter by member (volunteer_id in frontend terminology)
        db: Database session
        
    Returns:
        List of presence events, each with the participant's `user_name`
    """
    query = select(PresenceEvent).options(
        selectinload(PresenceEvent.attendance_record).selectinload(AttendanceRecord.member)
    )
    
    if session_id or member_id:
        query = query.join(PresenceEvent.attendance_record)
    
    if session_id:
        query = query.where(AttendanceRecord.session_id == session_id)
    
    if member_id:
        query = query.where(AttendanceRecord.member_id == member_id)
    
    query = query.order_by(PresenceEvent.recorded_at.desc())
    
    result = await db.execute(query)
    events = result.scalars().all()
    
    for event in events:
        record = event.attendance_record
        event.user_name = record.member.full_name if record and record.member else None
    
    return events
