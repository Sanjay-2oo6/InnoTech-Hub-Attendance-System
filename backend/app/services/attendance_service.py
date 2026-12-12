"""Attendance service - check-in with boundary detection (NO RADIUS)."""

from uuid import UUID, uuid4
from typing import Optional
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status, UploadFile
import os
import hashlib

from app.models.session import Session, SessionStatus
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.presence_event import PresenceEvent, PresenceEventType, PresenceStatus
from app.services import boundary_service


async def check_in(
    session_id: UUID,
    member_id: UUID,
    lat: float,
    lng: float,
    gps_accuracy: float,
    db: AsyncSession,
    photo_file: Optional[UploadFile] = None,
    photo_reference: Optional[str] = None,
) -> AttendanceRecord:
    """
    Check-in using boundary detection (NO Haversine distance).
    
    Supports both online (photo_file) and offline synchronization (photo_reference).
    Exactly one of photo_file or photo_reference must be provided.
    """
    from app.services import sessions_service
    
    # Validate photo source: exactly one must be provided
    if photo_file is None and photo_reference is None:
        raise HTTPException(422, detail={"code": "PHOTO_REQUIRED", "message": "Either photo_file or photo_reference must be provided"})
    
    if photo_file is not None and photo_reference is not None:
        raise HTTPException(422, detail={"code": "CONFLICTING_PHOTO_SOURCES", "message": "Cannot provide both photo_file and photo_reference"})
    
    # Get session
    result = await db.execute(select(Session).where(Session.id == session_id))
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Session not found"})
    
    # Compute current status
    computed_status = sessions_service.compute_session_status(session)
    if session.status != computed_status:
        session.status = computed_status
        await db.commit()
        await db.refresh(session)
    
    # Check session is open
    if session.status != SessionStatus.OPEN:
        raise HTTPException(422, detail={"code": "SESSION_NOT_OPEN", "message": "Session is not currently open for check-in"})
    
    # Check for duplicate
    dup_result = await db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == session_id,
            AttendanceRecord.member_id == member_id
        )
    )
    if dup_result.scalar_one_or_none():
        raise HTTPException(409, detail={"code": "DUPLICATE_CHECK_IN", "message": "You have already checked in to this session"})
    
    # Detect if inside boundary (NO HAVERSINE - use shapely)
    if session.boundary_type.value == "GEOJSON":
        inside = boundary_service.point_in_geojson(lat, lng, session.geojson)
        distance_meters = boundary_service.calculate_distance_to_boundary(lat, lng, session.geojson)
    elif session.boundary_type.value == "CAPTURED_POINTS":
        inside = boundary_service.point_in_captured_points(lat, lng, session.captured_points)
        # Convert captured points to GeoJSON for distance calculation
        geojson = boundary_service.convert_captured_points_to_geojson(session.captured_points)
        distance_meters = boundary_service.calculate_distance_to_boundary(lat, lng, geojson)
    else:
        raise HTTPException(500, detail={"code": "INVALID_BOUNDARY_TYPE", "message": "Unknown boundary type"})
    
    # Determine status
    if not inside:
        if gps_accuracy <= 30:
            raise HTTPException(422, detail={
                "code": "OUTSIDE_BOUNDARY",
                "message": "You are outside the event boundary"
            })
        else:
            final_status = AttendanceStatus.PENDING_VERIFICATION
            flag_reason = "GPS_ACCURACY_TOO_LOW"
    else:
        # Check if late
        # Handle both naive and timezone-aware datetimes (SQLite strips timezone info)
        if session.start_time.tzinfo is None:
            now = datetime.now()
        else:
            now = datetime.now(timezone.utc)
        grace_end = session.start_time + timedelta(minutes=session.grace_period_minutes)
        if now > grace_end:
            final_status = AttendanceStatus.LATE
        else:
            final_status = AttendanceStatus.PRESENT
        flag_reason = None
    
    # Handle photo
    if photo_file:
        # Online check-in: save uploaded photo
        photo_path = await save_photo(photo_file, member_id, session_id)
    else:
        # Offline check-in: validate and use pre-uploaded photo reference
        photo_path = await validate_and_associate_photo_reference(photo_reference, member_id, db)
    
    # Create attendance record
    attendance = AttendanceRecord(
        session_id=session_id,
        member_id=member_id,
        check_in_time=datetime.now(timezone.utc),
        latitude=lat,
        longitude=lng,
        gps_accuracy_meters=gps_accuracy,
        distance_meters=distance_meters,
        photo_path=photo_path,
        final_status=final_status,
        flag_reason=flag_reason
    )
    
    db.add(attendance)
    await db.flush()
    
    # Create CHECK_IN presence event
    presence_event = PresenceEvent(
        attendance_id=attendance.id,
        event_type=PresenceEventType.CHECK_IN,
        latitude=lat,
        longitude=lng,
        accuracy=gps_accuracy,
        provider="gps",
        captured_at=None,
        inside_boundary=inside,
        status=PresenceStatus.ACTIVE
    )
    
    db.add(presence_event)

    # Associate photo if using offline reference
    if photo_reference:
        await associate_photo_with_checkin(photo_reference, attendance.id, db)

    # Create audit log for check-in (before commit for atomicity)
    from app.models.activity_history import ActivityHistory, HistoryCategory, ActivityType

    audit_record = ActivityHistory(
        user_id=member_id,
        event_id=session_id,
        attendance_id=attendance.id,
        category=HistoryCategory.ATTENDANCE,
        activity_type=ActivityType.CHECK_IN,
        title="Check-In Recorded",
        description=f"Checked in to session (status: {final_status.value}, {'offline sync' if photo_reference else 'online'})",
        extra_data={
            "status": final_status.value,
            "inside_boundary": inside,
            "distance_meters": distance_meters,
            "gps_accuracy_meters": gps_accuracy,
            "is_offline_sync": photo_reference is not None,
            "flag_reason": flag_reason
        }
    )
    db.add(audit_record)

    # Commit all changes atomically
    await db.commit()
    await db.refresh(attendance)

    return attendance
async def save_photo(photo_file: UploadFile, member_id: UUID, session_id: UUID) -> str:
    """Save uploaded photo and return path."""
    # Validate photo
    await validate_photo(photo_file)
    
    # Create media directory
    media_dir = "media"
    os.makedirs(media_dir, exist_ok=True)
    
    # Generate filename
    ext = photo_file.filename.split(".")[-1] if "." in photo_file.filename else "jpg"
    filename = f"{session_id}_{member_id}.{ext}"
    filepath = os.path.join(media_dir, filename)
    
    # Save file
    with open(filepath, "wb") as f:
        content = await photo_file.read()
        f.write(content)
    
    return filepath


async def validate_photo(photo_file: UploadFile) -> None:
    """Validate uploaded photo file."""
    # Check content type
    if photo_file.content_type not in ["image/jpeg", "image/png"]:
        raise HTTPException(422, detail={"code": "INVALID_FILE_TYPE", "message": "Only JPEG and PNG photos are allowed"})
    
    # Check file size (max 5MB)
    content = await photo_file.read()
    await photo_file.seek(0)  # Reset for later reading
    
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, detail={"code": "FILE_TOO_LARGE", "message": "Photo must be less than 5MB"})


async def save_attendance_photo_upload(
    photo_file: UploadFile,
    member_id: UUID,
    device_id: UUID,
    db: AsyncSession
) -> tuple[str, UUID]:
    """
    Save pre-uploaded attendance photo for offline synchronization.
    
    Returns:
        Tuple of (photo_reference, upload_id)
    """
    from app.models.attendance_photo_upload import AttendancePhotoUpload
    
    # Validate photo
    await validate_photo(photo_file)
    
    # Create storage directory
    media_dir = "media/attendance"
    now = datetime.now(timezone.utc)
    date_path = now.strftime("%Y/%m/%d")
    full_dir = os.path.join(media_dir, date_path)
    os.makedirs(full_dir, exist_ok=True)
    
    # Generate unique filename
    upload_id = UUID(str(uuid4()))
    ext = photo_file.filename.split(".")[-1] if "." in photo_file.filename else "jpg"
    filename = f"{upload_id}.{ext}"
    photo_reference = os.path.join(full_dir, filename).replace("\\", "/")
    
    # Save file
    with open(photo_reference, "wb") as f:
        content = await photo_file.read()
        f.write(content)
    
    # Create tracking record
    upload_record = AttendancePhotoUpload(
        id=upload_id,
        member_id=member_id,
        device_id=device_id,
        photo_reference=photo_reference,
        uploaded_at=now,
        created_at=now
    )
    
    db.add(upload_record)
    await db.commit()
    await db.refresh(upload_record)
    
    return photo_reference, upload_id


async def validate_and_associate_photo_reference(
    photo_reference: str,
    member_id: UUID,
    db: AsyncSession,
) -> str:
    """
    Validate photo reference for offline check-in synchronization.
    
    Verifies:
    - Photo upload record exists
    - Photo belongs to authenticated member
    - Photo file exists on disk
    - Photo not already associated with another check-in
    - Photo reference is within allowed directory
    
    Records security events for suspicious photo usage before rejecting.
    
    Returns:
        Validated photo_reference path
        
    Raises:
        HTTPException if validation fails
    """
    from app.models.attendance_photo_upload import AttendancePhotoUpload
    from app.services.security_event_service import create_security_event
    
    # Security: prevent path traversal
    normalized = os.path.normpath(photo_reference).replace("\\", "/")
    if ".." in normalized or not normalized.startswith("media/attendance/"):
        # Record security event for path traversal attempt
        await create_security_event(
            db=db,
            user_id=member_id,
            detection_type="PATH_TRAVERSAL_ATTEMPT",
            description=f"Attempted to use invalid photo reference path: {photo_reference}",
            device_information=None
        )
        raise HTTPException(422, detail={"code": "INVALID_PHOTO_REFERENCE", "message": "Invalid photo reference path"})
    
    # Find upload record
    result = await db.execute(
        select(AttendancePhotoUpload).where(
            AttendancePhotoUpload.photo_reference == photo_reference
        )
    )
    upload = result.scalar_one_or_none()
    
    if not upload:
        # Record security event for non-existent photo reference
        await create_security_event(
            db=db,
            user_id=member_id,
            detection_type="INVALID_PHOTO_REFERENCE",
            description=f"Attempted to use non-existent photo reference: {photo_reference}",
            device_information=None
        )
        raise HTTPException(404, detail={"code": "PHOTO_NOT_FOUND", "message": "Photo reference not found"})
    
    # Verify ownership
    if upload.member_id != member_id:
        # Record security event for unauthorized photo access
        await create_security_event(
            db=db,
            user_id=member_id,
            detection_type="UNAUTHORIZED_PHOTO_ACCESS",
            description=f"Attempted to use another member's photo reference: {photo_reference} (owner: {upload.member_id})",
            device_information=None
        )
        raise HTTPException(403, detail={"code": "PHOTO_FORBIDDEN", "message": "Photo belongs to another member"})
    
    # Check if already associated
    if upload.associated_checkin_id is not None:
        raise HTTPException(409, detail={"code": "PHOTO_ALREADY_USED", "message": "Photo already associated with a check-in"})
    
    # Verify file exists
    if not os.path.exists(photo_reference):
        raise HTTPException(404, detail={"code": "PHOTO_FILE_MISSING", "message": "Photo file not found on server"})
    
    return photo_reference


async def associate_photo_with_checkin(
    photo_reference: str,
    attendance_id: UUID,
    db: AsyncSession
) -> None:
    """Associate a pre-uploaded photo with a successful check-in."""
    from app.models.attendance_photo_upload import AttendancePhotoUpload
    
    result = await db.execute(
        select(AttendancePhotoUpload).where(
            AttendancePhotoUpload.photo_reference == photo_reference
        )
    )
    upload = result.scalar_one_or_none()
    
    if upload:
     upload.associated_checkin_id = attendance_id


async def get_attendance_history(member_id: UUID, db: AsyncSession):
    """Get member's attendance history."""
    from sqlalchemy.orm import selectinload
    
    result = await db.execute(
        select(AttendanceRecord)
        .options(selectinload(AttendanceRecord.session))
        .where(AttendanceRecord.member_id == member_id)
        .order_by(AttendanceRecord.created_at.desc())
    )
    return result.scalars().all()



async def check_out(
    attendance_id: UUID,
    member_id: UUID,
    lat: float,
    lng: float,
    accuracy: float,
    captured_at: Optional[datetime],
    db: AsyncSession
) -> AttendanceRecord:
    """
    Check out from an attendance session.
    
    Args:
        attendance_id: Attendance record ID
        member_id: Member performing check-out (for authorization)
        lat: Current latitude
        lng: Current longitude
        accuracy: GPS accuracy in meters
        captured_at: Client device timestamp (optional)
        db: Database session
        
    Returns:
        Updated attendance record with duration calculated
        
    Raises:
        404: Attendance not found
        403: Not authorized (not member's own attendance)
        409: Already checked out
    """
    from app.services import duration_service, presence_service
    
    # Get attendance record
    result = await db.execute(
        select(AttendanceRecord).where(AttendanceRecord.id == attendance_id)
    )
    attendance = result.scalar_one_or_none()
    
    if not attendance:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Attendance record not found"}
        )
    
    # Verify member owns this attendance
    if attendance.member_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You can only check out your own attendance"}
        )
    
    # Check if already checked out
    if attendance.checked_out:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ALREADY_CHECKED_OUT", "message": "Already checked out"}
        )
    
    # Calculate outside duration
    outside_minutes = await duration_service.calculate_outside_duration(attendance_id, db)
    
    # Set check-out time
    check_out_time = datetime.now(timezone.utc)
    
    # Calculate total duration
    total_minutes, inside_minutes = duration_service.calculate_attendance_duration(
        attendance.check_in_time,
        check_out_time,
        outside_minutes
    )
    
    # Update attendance record
    attendance.check_out_time = check_out_time
    attendance.attendance_duration_minutes = total_minutes
    attendance.outside_duration_minutes = outside_minutes
    attendance.checked_out = True
    
    # Create CHECK_OUT presence event
    await presence_service.record_presence_event(
        db=db,
        attendance_id=attendance_id,
        event_type="CHECK_OUT",
        lat=lat,
        lng=lng,
        accuracy=accuracy,
        provider="gps",
        captured_at=captured_at,
        inside_boundary=True,  # Check-out location not validated
        status="COMPLETED"  # Live monitoring lists them as finished, not present
    )
    
    await db.commit()
    await db.refresh(attendance)
    
    return attendance
