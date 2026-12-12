"""Sessions service - CRUD operations with boundary validation and M21 audit logging."""

from uuid import UUID
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.session import Session, SessionStatus
from app.models.attendance import AttendanceRecord
from app.models.user import User
from app.schemas.session import SessionCreate
from app.services import boundary_service


def compute_session_status(session: Session) -> SessionStatus:
    """
    Compute the current status of a session based on current time.
    
    Args:
        session: Session object
        
    Returns:
        Computed status (SCHEDULED, OPEN, or CLOSED)
    """
    # Normalize session times (SQLite strips timezone info on retrieval)
    # Must be done BEFORE timezone check for comparison consistency
    if session.start_time and session.start_time.tzinfo is None:
        session.start_time = session.start_time.replace(tzinfo=timezone.utc)
    if session.end_time and session.end_time.tzinfo is None:
        session.end_time = session.end_time.replace(tzinfo=timezone.utc)
    
    # Now compare using timezone-aware datetime
    now = datetime.now(timezone.utc)
    
    # If manually closed, respect that
    if session.status == SessionStatus.CLOSED:
        return SessionStatus.CLOSED
    
    # Compute based on time
    if now < session.start_time:
        return SessionStatus.SCHEDULED
    elif now >= session.start_time and now < session.end_time:
        return SessionStatus.OPEN
    else:
        return SessionStatus.CLOSED


async def create_session(data: SessionCreate, admin_id: UUID, db: AsyncSession) -> Session:
    """
    Create a new session with boundary validation and M21 audit logging.
    
    Args:
        data: Session creation data
        admin_id: Admin user ID
        db: Database session
        
    Returns:
        Created session
    """
    # Validate and convert boundary
    # Note: data.boundary is already a dict or list (not a Pydantic model) when Union[Dict, List] is used
    if data.boundary_type == "GEOJSON":
        # Validate GeoJSON - data.boundary is already a dict
        geojson = data.boundary
        boundary_service.validate_geojson(geojson)
        captured_points = None
    elif data.boundary_type == "CAPTURED_POINTS":
        # Validate captured points - data.boundary is already a list
        points = data.boundary
        boundary_service.validate_captured_points(points)
        # Convert to GeoJSON for storage
        geojson = boundary_service.convert_captured_points_to_geojson(points)
        captured_points = points
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "INVALID_BOUNDARY_TYPE",
                "message": "boundary_type must be GEOJSON or CAPTURED_POINTS"
            }
        )
    
    # Create session
    session = Session(
        title=data.title,
        purpose=data.purpose,
        date=data.date,
        start_time=data.start_time,
        end_time=data.end_time,
        grace_period_minutes=data.grace_period_minutes,
        boundary_type=data.boundary_type,
        geojson=geojson,
        captured_points=captured_points,
        gps_update_interval=data.gps_update_interval,
        outside_grace_period=data.outside_grace_period,
        auto_timeout_minutes=data.auto_timeout_minutes,
        created_by=admin_id,
        status=SessionStatus.SCHEDULED
    )
    
    db.add(session)
    await db.flush()
    
    # M21: Audit session creation
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            event_id=session.id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.SESSION_JOINED,  # Using closest available type
            title="Session Created",
            description=f"Admin created session '{session.title}'",
            extra_data={
                "session_id": str(session.id),
                "title": session.title,
                "date": session.date.isoformat(),
                "start_time": session.start_time.isoformat(),
                "end_time": session.end_time.isoformat(),
                "status": session.status.value
            },
            new_values={
                "title": session.title,
                "purpose": session.purpose,
                "status": session.status.value
            },
            actor_id=admin_id,
            retention_days=730  # Longer retention for session management
        )
    except Exception:
        # Don't let audit failure prevent session creation
        pass
    
    await db.commit()
    await db.refresh(session)
    
    return session


async def get_sessions(user: User, db: AsyncSession) -> List[Session]:
    """
    Get sessions based on user role with computed status.
    
    Args:
        user: Current user
        db: Database session
        
    Returns:
        List of sessions with updated status
    """
    if user.role.value == "admin":
        # Admins share one workspace: every admin sees every session
        result = await db.execute(
            select(Session).order_by(Session.created_at.desc())
        )
        sessions = result.scalars().all()
    else:
        # Member sees all sessions (we'll filter by computed status below)
        result = await db.execute(
            select(Session).order_by(Session.start_time)
        )
        sessions = result.scalars().all()
    
    # Update session status based on current time
    sessions_to_return = []
    for session in sessions:
        computed_status = compute_session_status(session)
        
        # Update in database if status changed
        if session.status != computed_status:
            session.status = computed_status
            db.add(session)
        
        # For members, only include OPEN sessions
        if user.role.value == "admin":
            sessions_to_return.append(session)
        elif computed_status == SessionStatus.OPEN:
            sessions_to_return.append(session)
    
    # Commit all status updates
    await db.commit()
    
    return sessions_to_return


async def get_session(session_id: UUID, user: User, db: AsyncSession) -> Session:
    """
    Get session detail with computed status and eagerly loaded attendance records.
    
    Args:
        session_id: Session ID
        user: Current user
        db: Database session
        
    Returns:
        Session with attendance records and member details
    """
    result = await db.execute(
        select(Session)
        .where(Session.id == session_id)
        .options(
            selectinload(Session.attendance_records).selectinload(AttendanceRecord.member)
        )
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Session not found"}
        )
    
    # Compute and update status
    computed_status = compute_session_status(session)
    if session.status != computed_status:
        session.status = computed_status
        await db.commit()
        await db.refresh(session)
    
    return session


async def close_session(session_id: UUID, admin_id: UUID, db: AsyncSession) -> Session:
    """
    Manually close a session with M21 audit logging.
    
    Args:
        session_id: Session ID
        admin_id: Admin user ID
        db: Database session
        
    Returns:
        Updated session
    """
    result = await db.execute(
        select(Session).where(Session.id == session_id)
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Session not found"}
        )
    
    if session.status == SessionStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ALREADY_CLOSED", "message": "Session is already closed"}
        )
    
    # Capture previous status
    previous_status = session.status.value
    
    session.status = SessionStatus.CLOSED
    await db.flush()
    
    # M21: Audit session closure
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            event_id=session_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.SESSION_COMPLETED,
            title="Session Manually Closed",
            description=f"Admin manually closed session '{session.title}'",
            extra_data={
                "session_id": str(session_id),
                "title": session.title,
                "manual_closure": True
            },
            previous_values={"status": previous_status},
            new_values={"status": session.status.value},
            actor_id=admin_id,
            retention_days=730
        )
    except Exception:
        pass
    
    await db.commit()
    await db.refresh(session)
    
    return session
