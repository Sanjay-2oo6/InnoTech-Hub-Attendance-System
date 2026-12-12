"""Duration calculation service for attendance tracking."""

from uuid import UUID
from typing import Tuple
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.presence_event import PresenceEvent, PresenceStatus


async def calculate_outside_duration(attendance_id: UUID, db: AsyncSession) -> int:
    """
    Calculate total minutes spent outside the venue.
    
    Args:
        attendance_id: Attendance record ID
        db: Database session
        
    Returns:
        Total minutes spent outside (rounded to nearest minute)
        
    Logic:
        - Find all presence events for this attendance
        - Track transitions from ACTIVE to OUTSIDE/LEFT
        - Track transitions from OUTSIDE/LEFT back to ACTIVE
        - Sum all time periods spent outside
    """
    # Get all presence events ordered by time
    result = await db.execute(
        select(PresenceEvent)
        .where(PresenceEvent.attendance_id == attendance_id)
        .order_by(PresenceEvent.recorded_at)
    )
    events = result.scalars().all()
    
    if not events:
        return 0
    
    total_outside_seconds = 0
    outside_start = None
    
    for event in events:
        current_status = event.status
        
        # Start tracking outside period
        if current_status in [PresenceStatus.OUTSIDE, PresenceStatus.LEFT] and outside_start is None:
            outside_start = event.recorded_at
        
        # End tracking outside period
        elif current_status == PresenceStatus.ACTIVE and outside_start is not None:
            duration = (event.recorded_at - outside_start).total_seconds()
            total_outside_seconds += duration
            outside_start = None
    
    # If still outside at check-out, calculate from last event to now
    if outside_start is not None:
        duration = (datetime.now(outside_start.tzinfo) - outside_start).total_seconds()
        total_outside_seconds += duration
    
    # Convert to minutes (rounded)
    return round(total_outside_seconds / 60)


def calculate_attendance_duration(
    check_in_time: datetime,
    check_out_time: datetime,
    outside_minutes: int
) -> Tuple[int, int]:
    """
    Calculate total attendance duration and inside duration.
    
    Args:
        check_in_time: Check-in timestamp
        check_out_time: Check-out timestamp
        outside_minutes: Total minutes spent outside
        
    Returns:
        Tuple of (total_minutes, inside_minutes)
    """
    # SQLite (used by the tests) returns stored times without their UTC offset
    if check_in_time.tzinfo is None and check_out_time.tzinfo is not None:
        check_in_time = check_in_time.replace(tzinfo=timezone.utc)
    
    total_seconds = (check_out_time - check_in_time).total_seconds()
    total_minutes = round(total_seconds / 60)
    inside_minutes = max(0, total_minutes - outside_minutes)
    
    return total_minutes, inside_minutes
