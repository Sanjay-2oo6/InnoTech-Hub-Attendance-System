"""Reports service - Excel export with Phase 2 enhancements."""

from uuid import UUID
from io import BytesIO
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment

from app.models.session import Session
from app.models.attendance import AttendanceRecord
from app.models.presence_event import PresenceEvent
from app.models.user import User
from app.models.activity import Activity
from app.models.activity_assignment import ActivityAssignment
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence
from app.models.review import Review


async def generate_attendance_excel_without_owner_check(session_id: UUID, db: AsyncSession) -> BytesIO:
    """
    Generate Excel attendance report with Phase 2 data.
    ISSUE #3 FIX: Removed admin_id filter - any admin can export any session.
    """
    
    # Get session (no owner check)
    result = await db.execute(
        select(Session).where(Session.id == session_id)
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Session not found"})
    
    # Get attendance records with user info
    result = await db.execute(
        select(AttendanceRecord, User)
        .join(User, AttendanceRecord.member_id == User.id)
        .where(AttendanceRecord.session_id == session_id)
        .order_by(AttendanceRecord.check_in_time)
    )
    records = result.all()
    
    # Create workbook
    wb = Workbook()
    
    # === Sheet 1: Attendance Summary (Enhanced with Phase 2) ===
    ws1 = wb.active
    ws1.title = "Attendance Summary"
    
    # Headers
    headers = [
        "Member ID", "Name", "Session", "Date",
        "Check-in Time", "Check-out Time",
        "Total Duration (min)", "Inside Duration (min)", "Outside Duration (min)",
        "GPS Accuracy (m)", "Final Status", "Checked Out"
    ]
    ws1.append(headers)
    
    # Style headers
    for cell in ws1[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for attendance, user in records:
        # Calculate inside duration
        inside_duration = None
        if attendance.attendance_duration_minutes and attendance.outside_duration_minutes is not None:
            inside_duration = attendance.attendance_duration_minutes - attendance.outside_duration_minutes
        
        ws1.append([
            str(attendance.member_id),
            user.full_name,
            session.title,
            str(session.date),
            str(attendance.check_in_time) if attendance.check_in_time else "",
            str(attendance.check_out_time) if attendance.check_out_time else "",
            attendance.attendance_duration_minutes if attendance.attendance_duration_minutes else "",
            inside_duration if inside_duration is not None else "",
            attendance.outside_duration_minutes if attendance.outside_duration_minutes is not None else "",
            attendance.gps_accuracy_meters,
            attendance.final_status.value,
            "Yes" if attendance.checked_out else "No"
        ])
    
    # === Sheet 2: Presence Events (Phase 2 New) ===
    ws2 = wb.create_sheet("Presence Events")
    
    # Headers
    event_headers = [
        "Member ID", "Member Name", "Attendance ID",
        "Event Type", "Timestamp", "Latitude", "Longitude",
        "GPS Accuracy (m)", "Inside Boundary", "Status"
    ]
    ws2.append(event_headers)
    
    # Style headers
    for cell in ws2[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Get all presence events for this session
    for attendance, user in records:
        # Get presence events for this attendance
        events_result = await db.execute(
            select(PresenceEvent)
            .where(PresenceEvent.attendance_id == attendance.id)
            .order_by(PresenceEvent.recorded_at)
        )
        events = events_result.scalars().all()
        
        for event in events:
            ws2.append([
                str(attendance.member_id),
                user.full_name,
                str(attendance.id),
                event.event_type.value,
                str(event.recorded_at),
                event.latitude,
                event.longitude,
                event.accuracy if event.accuracy else "",
                "Yes" if event.inside_boundary else "No",
                event.status.value if event.status else ""
            ])
    
    # === Sheet 3: Photo Evidence ===
    ws3 = wb.create_sheet("Photo Evidence")
    
    # Headers
    photo_headers = ["Member ID", "Member Name", "Session ID", "Photo Reference", "Capture Time"]
    ws3.append(photo_headers)
    
    # Style headers
    for cell in ws3[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for attendance, user in records:
        ws3.append([
            str(attendance.member_id),
            user.full_name,
            str(session_id),
            attendance.photo_path,
            str(attendance.check_in_time)
        ])
    
    # Auto-adjust column widths for all sheets
    for ws in [ws1, ws2, ws3]:
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output


async def generate_attendance_excel(session_id: UUID, admin_id: UUID, db: AsyncSession) -> BytesIO:
    """Generate Excel attendance report. Any admin can export any session."""
    return await generate_attendance_excel_without_owner_check(session_id, db)


async def generate_activity_report_excel(activity_id: UUID, admin_id: UUID, db: AsyncSession) -> BytesIO:
    """
    Generate comprehensive activity report with assignments, progress, evidence, and reviews.
    
    Milestone 17: Activity Reporting
    """
    
    # Get activity
    result = await db.execute(
        select(Activity).where(Activity.id == activity_id)
    )
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Activity not found"})
    
    # Get all assignments with related data
    result = await db.execute(
        select(ActivityAssignment)
        .where(ActivityAssignment.activity_id == activity_id)
        .options(
            joinedload(ActivityAssignment.member),
            joinedload(ActivityAssignment.progress_updates).joinedload(ProgressUpdate.evidence_items),
            joinedload(ActivityAssignment.reviews).joinedload(Review.reviewer)
        )
        .order_by(ActivityAssignment.created_at)
    )
    assignments = result.unique().scalars().all()
    
    # Create workbook
    wb = Workbook()
    
    # === Sheet 1: Assignment Summary ===
    ws1 = wb.active
    ws1.title = "Assignment Summary"
    
    # Headers
    headers = [
        "Assignment ID", "Member Name", "Member Email", "Status",
        "Assigned At", "Started At", "Submitted At", "Verified At",
        "Progress Updates", "Evidence Count", "Review Status"
    ]
    ws1.append(headers)
    
    # Style headers
    for cell in ws1[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for assignment in assignments:
        # Count evidence across all progress updates
        evidence_count = sum(len(pu.evidence_items) for pu in assignment.progress_updates)
        
        # Get latest review status
        review_status = ""
        if assignment.reviews:
            latest_review = max(assignment.reviews, key=lambda r: r.reviewed_at)
            review_status = f"{latest_review.decision.value} by {latest_review.reviewer.full_name}"
        
        ws1.append([
            str(assignment.id),
            assignment.member.full_name,
            assignment.member.email,
            assignment.status.value,
            str(assignment.created_at) if assignment.created_at else "",
            str(assignment.started_at) if assignment.started_at else "",
            str(assignment.submitted_at) if assignment.submitted_at else "",
            str(assignment.verified_at) if assignment.verified_at else "",
            len(assignment.progress_updates),
            evidence_count,
            review_status
        ])
    
    # === Sheet 2: Progress History ===
    ws2 = wb.create_sheet("Progress History")
    
    # Headers
    progress_headers = [
        "Assignment ID", "Member Name", "Progress Title", "Description",
        "Created At", "Photo Count", "Video Count"
    ]
    ws2.append(progress_headers)
    
    # Style headers
    for cell in ws2[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for assignment in assignments:
        for progress in sorted(assignment.progress_updates, key=lambda p: p.created_at):
            # Count evidence types
            photo_count = sum(1 for e in progress.evidence_items if str(e.evidence_type) == "PHOTO")
            video_count = sum(1 for e in progress.evidence_items if str(e.evidence_type) == "VIDEO")
            
            ws2.append([
                str(assignment.id),
                assignment.member.full_name,
                progress.title,
                progress.description if progress.description else "",
                str(progress.created_at),
                photo_count,
                video_count
            ])
    
    # === Sheet 3: Evidence References ===
    ws3 = wb.create_sheet("Evidence References")
    
    # Headers
    evidence_headers = [
        "Assignment ID", "Member Name", "Progress Title", "Evidence Type",
        "File Path", "File Size (bytes)", "Uploaded At"
    ]
    ws3.append(evidence_headers)
    
    # Style headers
    for cell in ws3[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for assignment in assignments:
        for progress in assignment.progress_updates:
            for evidence in sorted(progress.evidence_items, key=lambda e: e.created_at):
                ws3.append([
                    str(assignment.id),
                    assignment.member.full_name,
                    progress.title,
                    str(evidence.evidence_type),
                    evidence.file_path,
                    evidence.file_size_bytes if evidence.file_size_bytes else "",
                    str(evidence.created_at)
                ])
    
    # === Sheet 4: Review History ===
    ws4 = wb.create_sheet("Review History")
    
    # Headers
    review_headers = [
        "Assignment ID", "Member Name", "Reviewer Name", "Decision",
        "Remarks", "Reviewed At"
    ]
    ws4.append(review_headers)
    
    # Style headers
    for cell in ws4[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for assignment in assignments:
        for review in sorted(assignment.reviews, key=lambda r: r.reviewed_at):
            ws4.append([
                str(assignment.id),
                assignment.member.full_name,
                review.reviewer.full_name,
                review.decision.value,
                review.remarks if review.remarks else "",
                str(review.reviewed_at)
            ])
    
    # Auto-adjust column widths for all sheets
    for ws in [ws1, ws2, ws3, ws4]:
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output



async def generate_activities_bulk_excel(
    admin_id: UUID,
    db: AsyncSession,
    event_id: UUID = None,
    category: str = None,
    priority: str = None,
    status: str = None
) -> BytesIO:
    """
    Generate bulk activities report with optional filters.
    
    Contract: GET /reports/activities.xlsx
    """
    
    # Build query with filters
    query = select(Activity)
    
    if event_id:
        query = query.where(Activity.session_id == event_id)
    if category:
        query = query.where(Activity.category == category)
    if priority:
        from app.models.activity import ActivityPriority
        try:
            priority_enum = ActivityPriority[priority.upper()]
            query = query.where(Activity.priority == priority_enum)
        except KeyError:
            pass  # Invalid priority, ignore filter
    if status:
        from app.models.activity import ActivityStatus
        try:
            status_enum = ActivityStatus[status.upper()]
            query = query.where(Activity.status == status_enum)
        except KeyError:
            pass  # Invalid status, ignore filter
    
    query = query.order_by(Activity.created_at.desc())
    
    result = await db.execute(query)
    activities = result.scalars().all()
    
    # Create workbook
    wb = Workbook()
    
    # === Sheet 1: Activity Summary ===
    ws1 = wb.active
    ws1.title = "Activity Summary"
    
    # Headers
    headers = [
        "Activity ID", "Title", "Category", "Priority", "Status",
        "Created At", "Updated At", "Session ID"
    ]
    ws1.append(headers)
    
    # Style headers
    for cell in ws1[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Data rows
    for activity in activities:
        ws1.append([
            str(activity.id),
            activity.title,
            activity.category,
            activity.priority.value,
            activity.status.value,
            str(activity.created_at),
            str(activity.updated_at),
            str(activity.session_id) if activity.session_id else ""
        ])
    
    # === Sheet 2: Assignment Summary ===
    ws2 = wb.create_sheet("Assignment Summary")
    
    # Headers
    assignment_headers = [
        "Activity ID", "Activity Title", "Assignment ID", "Member Email",
        "Status", "Assigned At", "Started At", "Submitted At"
    ]
    ws2.append(assignment_headers)
    
    # Style headers
    for cell in ws2[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Get all assignments for these activities
    for activity in activities:
        assignments_result = await db.execute(
            select(ActivityAssignment)
            .where(ActivityAssignment.activity_id == activity.id)
            .options(joinedload(ActivityAssignment.member))
            .order_by(ActivityAssignment.created_at)
        )
        assignments = assignments_result.unique().scalars().all()
        
        for assignment in assignments:
            ws2.append([
                str(activity.id),
                activity.title,
                str(assignment.id),
                assignment.member.email,
                assignment.status.value,
                str(assignment.created_at),
                str(assignment.started_at) if assignment.started_at else "",
                str(assignment.submitted_at) if assignment.submitted_at else ""
            ])
    
    # === Sheet 3: Evidence Summary ===
    ws3 = wb.create_sheet("Evidence Summary")
    
    # Headers
    evidence_headers = [
        "Activity ID", "Activity Title", "Assignment ID", "Member Email",
        "Evidence Type", "File Path", "Created At"
    ]
    ws3.append(evidence_headers)
    
    # Style headers
    for cell in ws3[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Get evidence for all activities
    for activity in activities:
        assignments_result = await db.execute(
            select(ActivityAssignment)
            .where(ActivityAssignment.activity_id == activity.id)
            .options(
                joinedload(ActivityAssignment.member),
                joinedload(ActivityAssignment.progress_updates).joinedload(ProgressUpdate.evidence_items)
            )
        )
        assignments = assignments_result.unique().scalars().all()
        
        for assignment in assignments:
            for progress in assignment.progress_updates:
                for evidence in progress.evidence_items:
                    ws3.append([
                        str(activity.id),
                        activity.title,
                        str(assignment.id),
                        assignment.member.email,
                        str(evidence.evidence_type),
                        evidence.file_path,
                        str(evidence.created_at)
                    ])
    
    # === Sheet 4: Review Summary ===
    ws4 = wb.create_sheet("Review Summary")
    
    # Headers
    review_headers = [
        "Activity ID", "Activity Title", "Assignment ID", "Member Email",
        "Reviewer Email", "Decision", "Reviewed At"
    ]
    ws4.append(review_headers)
    
    # Style headers
    for cell in ws4[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Get reviews for all activities
    for activity in activities:
        assignments_result = await db.execute(
            select(ActivityAssignment)
            .where(ActivityAssignment.activity_id == activity.id)
            .options(
                joinedload(ActivityAssignment.member),
                joinedload(ActivityAssignment.reviews).joinedload(Review.reviewer)
            )
        )
        assignments = assignments_result.unique().scalars().all()
        
        for assignment in assignments:
            for review in assignment.reviews:
                ws4.append([
                    str(activity.id),
                    activity.title,
                    str(assignment.id),
                    assignment.member.email,
                    review.reviewer.email,
                    review.decision.value,
                    str(review.reviewed_at)
                ])
    
    # === Sheet 5: Activity Statistics ===
    ws5 = wb.create_sheet("Activity Statistics")
    
    # Calculate statistics
    from collections import Counter
    status_counts = Counter(a.status.value for a in activities)
    priority_counts = Counter(a.priority.value for a in activities)
    category_counts = Counter(a.category for a in activities)
    
    # Statistics headers
    ws5.append(["Metric", "Value"])
    ws5[1][0].font = Font(bold=True)
    ws5[1][1].font = Font(bold=True)
    
    ws5.append(["Total Activities", len(activities)])
    ws5.append([])
    
    ws5.append(["Status Breakdown", ""])
    ws5[len(ws5['A']) - 1][0].font = Font(bold=True)
    for status, count in status_counts.items():
        ws5.append([f"  {status}", count])
    
    ws5.append([])
    ws5.append(["Priority Breakdown", ""])
    ws5[len(ws5['A']) - 1][0].font = Font(bold=True)
    for priority, count in priority_counts.items():
        ws5.append([f"  {priority}", count])
    
    ws5.append([])
    ws5.append(["Category Breakdown", ""])
    ws5[len(ws5['A']) - 1][0].font = Font(bold=True)
    for category, count in category_counts.items():
        ws5.append([f"  {category}", count])
    
    # Auto-adjust column widths for all sheets
    for ws in [ws1, ws2, ws3, ws4, ws5]:
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output
