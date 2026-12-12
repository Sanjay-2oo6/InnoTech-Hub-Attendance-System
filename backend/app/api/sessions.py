"""Sessions API routes."""

from uuid import UUID
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.schemas.session import SessionCreate, SessionRead, SessionListItem, SessionDetailRead
from app.schemas.live_status import SessionLiveStatus
from app.schemas.activity import ActivityRead
from app.services import sessions_service, live_status_service
from app.models.activity import Activity, ActivityStatus
from app.models.session import Session
from app.models.activity_assignment import ActivityAssignment

router = APIRouter()


@router.post("", response_model=SessionRead, status_code=201)
async def create_session(
    data: SessionCreate,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create a new session (admin only)."""
    session = await sessions_service.create_session(data, current_user.id, db)
    return session


@router.get("", response_model=List[SessionListItem])
async def list_sessions(
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List sessions (role-filtered)."""
    sessions = await sessions_service.get_sessions(current_user, db)
    return sessions


@router.get("/{session_id}", response_model=SessionDetailRead)
async def get_session(
    session_id: UUID,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get session detail with attendance records.
    
    Admins see every attendee. A member sees only their own record: other
    people's names, arrival times and distances are not theirs to read.
    """
    session = await sessions_service.get_session(session_id, current_user, db)
    detail = SessionDetailRead.model_validate(session)
    
    if current_user.role != "admin":
        detail.attendance_records = [
            record for record in detail.attendance_records
            if record.member_id == current_user.id
        ]
    
    return detail


@router.patch("/{session_id}/close", response_model=SessionRead)
async def close_session(
    session_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Close a session (admin only)."""
    session = await sessions_service.close_session(session_id, current_user.id, db)
    return session



@router.get("/{session_id}/live-status", response_model=SessionLiveStatus)
async def get_session_live_status(
    session_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get real-time attendance status for a session (admin only)."""
    status = await live_status_service.get_session_live_status(session_id, db)
    return status


@router.get("/{session_id}/activities", response_model=List[ActivityRead])
async def get_session_activities(
    session_id: UUID,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get activities for a specific session (session-scoped discovery).
    
    Authorization:
    - Member: Returns ONLY published activities for the session
    - Admin: Returns ALL activities for the session (any status)
    """
    
    # Verify session exists
    result = await db.execute(select(Session).where(Session.id == session_id))
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SESSION_NOT_FOUND", "message": "Session not found"}
        )
    
    # Build query based on role
    query = select(Activity).where(Activity.session_id == session_id)
    
    if current_user.role == "member":
        # Members see only published activities
        query = query.where(Activity.status == ActivityStatus.PUBLISHED)
    # Admins see all activities (no additional filter)
    
    # Order by creation date
    query = query.order_by(Activity.created_at.desc())
    
    # Execute query
    result = await db.execute(query)
    activities = result.scalars().all()
    
    # Populate session_title and assignment_count for each activity
    for activity in activities:
        activity.session_title = session.title
        
        # Count assignments
        count_query = select(func.count()).select_from(ActivityAssignment).where(
            ActivityAssignment.activity_id == activity.id
        )
        count_result = await db.execute(count_query)
        activity.assignment_count = count_result.scalar() or 0
    
    return list(activities)
