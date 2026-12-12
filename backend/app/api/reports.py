"""Reports API routes."""

from datetime import datetime
from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.security import require_admin
from app.services import reports_service, statistics_service
from app.services.statistics_service import Statistics
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus

router = APIRouter()


@router.get("/attendance.xlsx")
async def export_attendance(
    session_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Export attendance report as Excel."""
    excel_file = await reports_service.generate_attendance_excel(session_id, current_user.id, db)
    
    return StreamingResponse(
        excel_file,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=attendance_{session_id}.xlsx"}
    )


@router.get("/activities.xlsx")
async def export_activities_report(
    event_id: Optional[UUID] = Query(None, description="Filter by event"),
    category: Optional[str] = Query(None, description="Filter by category"),
    priority: Optional[str] = Query(None, description="Filter by priority"),
    status: Optional[str] = Query(None, description="Filter by activity status"),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Export bulk activities report as Excel with optional filters.
    
    Contract: GET /reports/activities.xlsx
    """
    excel_file = await reports_service.generate_activities_bulk_excel(
        admin_id=current_user.id,
        db=db,
        event_id=event_id,
        category=category,
        priority=priority,
        status=status
    )
    
    return StreamingResponse(
        excel_file,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=activities_report.xlsx"}
    )


@router.get("/activities/{activity_id}.xlsx")
async def export_activity_report(
    activity_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Export comprehensive activity report as Excel.
    
    Includes assignments, progress history, evidence references, and review history.
    
    Contract: GET /reports/activities/{activityId}.xlsx
    """
    excel_file = await reports_service.generate_activity_report_excel(activity_id, current_user.id, db)
    
    return StreamingResponse(
        excel_file,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=activity_report_{activity_id}.xlsx"}
    )


@router.get("/activity-statistics")
async def get_activity_statistics(
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Get aggregate activity statistics by assignment status.
    
    Per API Contract: Returns counts for total_activities, assigned, in_progress,
    under_review, verified, needs_changes, cancelled.
    """
    from app.models.activity import Activity, ActivityStatus
    
    # Count assignments by status
    assignment_query = (
        select(
            ActivityAssignment.status,
            func.count(ActivityAssignment.id).label('count')
        )
        .group_by(ActivityAssignment.status)
    )
    
    assignment_result = await db.execute(assignment_query)
    assignment_rows = assignment_result.all()
    
    # Count total activities
    activity_count_query = select(func.count(Activity.id))
    total_activities_result = await db.execute(activity_count_query)
    total_activities = total_activities_result.scalar() or 0
    
    # Count cancelled activities
    cancelled_query = select(func.count(Activity.id)).where(Activity.status == ActivityStatus.CANCELLED)
    cancelled_result = await db.execute(cancelled_query)
    cancelled_count = cancelled_result.scalar() or 0
    
    # Build statistics dict with all statuses (default to 0)
    statistics = {
        'total_activities': total_activities,
        'assigned': 0,
        'in_progress': 0,
        'under_review': 0,  # Maps to UNDER_REVIEW database enum
        'verified': 0,       # Maps to VERIFIED database enum
        'needs_changes': 0,  # Maps to NEEDS_CHANGES database enum
        'cancelled': cancelled_count
    }
    
    # Map database enum values to API contract field names
    status_mapping = {
        AssignmentStatus.ASSIGNED: 'assigned',
        AssignmentStatus.IN_PROGRESS: 'in_progress',
        AssignmentStatus.UNDER_REVIEW: 'under_review',  # Database enum is UNDER_REVIEW
        AssignmentStatus.VERIFIED: 'verified',          # Database enum is VERIFIED
        AssignmentStatus.NEEDS_CHANGES: 'needs_changes' # Database enum is NEEDS_CHANGES
    }
    
    for status, count in assignment_rows:
        api_field = status_mapping.get(status)
        if api_field:
            statistics[api_field] = count
    
    return {
        "success": True,
        "message": "Activity statistics retrieved successfully.",
        "data": statistics
    }


@router.get("/events")
async def get_events_report(
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Summary of every session that has started, newest first."""
    return {
        "success": True,
        "message": "Events report retrieved successfully.",
        "data": (await Statistics.load(db)).events()
    }


@router.get("/attendance")
async def get_attendance_report(
    event_id: Optional[UUID] = Query(None),
    from_date: Optional[datetime] = Query(None, alias="from"),
    to_date: Optional[datetime] = Query(None, alias="to"),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Attendance totals for one session, or for all that have started.
    
    `total_registered` is the number of people who were members by the time of
    each session, because members do not sign up for sessions individually.
    """
    statistics = await Statistics.load(db, event_id, from_date, to_date)
    return {
        "success": True,
        "message": "Attendance report retrieved successfully.",
        "data": statistics.attendance()
    }


@router.get("/presence")
async def get_presence_report(
    event_id: UUID = Query(...),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Boundary exits, returns and time on site for one session."""
    return {
        "success": True,
        "message": "Presence report retrieved successfully.",
        "data": (await Statistics.load(db, event_id)).presence_summary()
    }


@router.get("/volunteers")
async def get_volunteers_report(
    event_id: Optional[UUID] = Query(None),
    user_id: Optional[UUID] = Query(None),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Participation of every member, or of one, optionally in a single session."""
    return {
        "success": True,
        "message": "Volunteers report retrieved successfully.",
        "data": (await Statistics.load(db, event_id)).volunteers(user_id)
    }


@router.get("/export")
async def export_report(
    report: str = Query(..., description="Report type: ATTENDANCE, PRESENCE, VOLUNTEERS, EVENTS"),
    format: str = Query(..., description="Export format: CSV or XLSX"),
    event_id: Optional[UUID] = Query(None, description="Filter by event (required for ATTENDANCE reports)"),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Export report data in CSV or XLSX format.
    
    Per API Contract: GET /reports/export?report=&format=&event_id=
    
    Supported report types: ATTENDANCE, PRESENCE, VOLUNTEERS, EVENTS
    Supported formats: CSV, XLSX
    
    ISSUE #3 FIX: Added event_id parameter support for attendance reports
    """
    
    if format.upper() not in ("CSV", "XLSX"):
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_FORMAT", "message": "Invalid export format. Supported: CSV, XLSX"}
        )
    
    if report.upper() not in ("ATTENDANCE", "PRESENCE", "VOLUNTEERS", "EVENTS"):
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_REPORT_TYPE", "message": "Invalid report type. Supported: ATTENDANCE, PRESENCE, VOLUNTEERS, EVENTS"}
        )
    
    # ISSUE #3 FIX: For ATTENDANCE reports, require event_id
    if report.upper() == "ATTENDANCE":
        if not event_id:
            raise HTTPException(
                status_code=422,
                detail={"code": "MISSING_EVENT_ID", "message": "event_id is required for attendance reports"}
            )
        
        # Use existing attendance Excel export with event_id
        if format.upper() == "XLSX":
            # ISSUE #3 FIX: Remove admin_id filter - allow any admin to export any session
            excel_file = await reports_service.generate_attendance_excel_without_owner_check(event_id, db)
            return StreamingResponse(
                excel_file,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename=attendance_{event_id}.xlsx"}
            )
        else:
            # CSV format for attendance - generate from same query
            import io
            import csv
            
            # Get session
            from app.models.session import Session
            result = await db.execute(select(Session).where(Session.id == event_id))
            session = result.scalar_one_or_none()
            
            if not session:
                raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Session not found"})
            
            # Get attendance records
            from app.models.attendance import AttendanceRecord
            from app.models.user import User
            result = await db.execute(
                select(AttendanceRecord, User)
                .join(User, AttendanceRecord.member_id == User.id)
                .where(AttendanceRecord.session_id == event_id)
                .order_by(AttendanceRecord.check_in_time)
            )
            records = result.all()
            
            # Build CSV
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["Member ID", "Name", "Session", "Date", "Check-in Time", "Check-out Time", 
                           "Total Duration (min)", "GPS Accuracy (m)", "Final Status", "Checked Out"])
            
            for attendance, user in records:
                writer.writerow([
                    str(attendance.member_id),
                    user.full_name,
                    session.title,
                    str(session.date),
                    str(attendance.check_in_time) if attendance.check_in_time else "",
                    str(attendance.check_out_time) if attendance.check_out_time else "",
                    attendance.attendance_duration_minutes if attendance.attendance_duration_minutes else "",
                    attendance.gps_accuracy_meters,
                    attendance.final_status.value,
                    "Yes" if attendance.checked_out else "No"
                ])
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename=attendance_{event_id}.csv"}
            )
    
    statistics = await Statistics.load(db, event_id)
    table = statistics_service.export_table(statistics, report.upper())
    if format.upper() == "CSV":
        content, media_type = statistics_service.to_csv(table), "text/csv"
    else:
        content = statistics_service.to_xlsx(table, report.capitalize())
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition":
                 f"attachment; filename={report.lower()}_report.{format.lower()}"}
    )
