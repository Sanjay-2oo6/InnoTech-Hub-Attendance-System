"""Attendance API routes."""

from uuid import UUID
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_member
from app.schemas.attendance import (
    AttendanceCheckInResponse, 
    AttendanceHistoryItem,
    AttendanceCheckOut,
    AttendanceCheckOutResponse
)
from app.services import attendance_service

router = APIRouter()


@router.post("/check-in", response_model=AttendanceCheckInResponse, status_code=201)
async def check_in(
    session_id: UUID = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    gps_accuracy_meters: float = Form(...),
    photo: UploadFile = File(...),
    current_user = Depends(require_member),
    db: AsyncSession = Depends(get_db)
):
    """Check in to a session (member only)."""
    attendance = await attendance_service.check_in(
        session_id=session_id,
        member_id=current_user.id,
        lat=latitude,
        lng=longitude,
        gps_accuracy=gps_accuracy_meters,
        photo_file=photo,
        db=db
    )
    return attendance


@router.get("/history", response_model=List[AttendanceHistoryItem])
async def get_attendance_history(
    current_user = Depends(require_member),
    db: AsyncSession = Depends(get_db)
):
    """Get member's attendance history."""
    records = await attendance_service.get_attendance_history(current_user.id, db)
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "session_title": r.session.title,
            "check_in_time": r.check_in_time,
            "check_out_time": r.check_out_time,
            "checked_out": bool(r.checked_out),
            "final_status": r.final_status.value
        }
        for r in records
    ]


@router.get("/current-session")
async def get_current_session(
    current_user = Depends(require_member),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the member's currently active session.
    
    Returns session_id and session_title if member is checked in to an open session,
    otherwise returns null.
    
    Authorization: Member only
    """
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.models.attendance import AttendanceRecord
    from app.models.session import Session, SessionStatus
    
    # Find the most recent unchecked-out attendance record for this member
    # Use selectinload to eagerly fetch the related Session (avoids lazy-loading in async context)
    query = (
        select(AttendanceRecord)
        .where(AttendanceRecord.member_id == current_user.id)
        .where(AttendanceRecord.check_out_time.is_(None))
        .where(AttendanceRecord.checked_out == False)
        .order_by(AttendanceRecord.check_in_time.desc())
        .limit(1)
        .options(selectinload(AttendanceRecord.session))
    )
    
    result = await db.execute(query)
    current_attendance = result.scalar_one_or_none()
    
    if not current_attendance:
        return None
    
    # Session is now eagerly loaded, no lazy-loading issues
    session = current_attendance.session
    if session.status != SessionStatus.OPEN:
        return None
    
    return {
        "session_id": str(current_attendance.session_id),
        "session_title": session.title
    }



@router.post("/check-out", response_model=AttendanceCheckOutResponse)
async def check_out(
    data: AttendanceCheckOut,
    current_user = Depends(require_member),
    db: AsyncSession = Depends(get_db)
):
    """Check out from a session (member only)."""
    attendance = await attendance_service.check_out(
        attendance_id=data.attendance_id,
        member_id=current_user.id,
        lat=data.latitude,
        lng=data.longitude,
        accuracy=data.accuracy,
        captured_at=data.captured_at,
        db=db
    )
    return attendance
