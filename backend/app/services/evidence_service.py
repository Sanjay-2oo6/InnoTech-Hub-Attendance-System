"""Evidence service for photo and video uploads."""

import os
import uuid as uuid_lib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.evidence import Evidence, EvidenceType
from app.models.progress_update import ProgressUpdate


# Storage directory for evidence files
EVIDENCE_STORAGE_DIR = Path(os.getenv("EVIDENCE_STORAGE_PATH", "./storage/evidence"))
EVIDENCE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# File constraints
MAX_PHOTOS_PER_ASSIGNMENT = 10
MAX_VIDEOS_PER_ASSIGNMENT = 2
MAX_PHOTO_SIZE_MB = 5
MAX_VIDEO_SIZE_MB = 100
MAX_VIDEO_DURATION_SECONDS = 60

ALLOWED_PHOTO_TYPES = {"image/jpeg", "image/jpg", "image/png"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm"}

# Evidence is opened by <img> and <video> tags, which cannot send a sign-in
# header. Each link therefore carries its own proof of access: a signed token
# that names one file and stops working after this long.
EVIDENCE_LINK_LIFETIME = timedelta(hours=1)
EVIDENCE_LINK_PURPOSE = "evidence-file"

# The stored extension comes from the uploader's file name, so only known media
# is served as what it claims to be. Anything else is a plain download.
EVIDENCE_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
}


def create_evidence_link(file_path: str) -> str:
    """
    Return the file's path with a token that allows opening it for a while.
    
    Only call this for a user who has already been allowed to see the evidence.
    """
    path = file_path.replace("\\", "/")
    token = create_access_token(
        {"purpose": EVIDENCE_LINK_PURPOSE, "path": path},
        expires_delta=EVIDENCE_LINK_LIFETIME
    )
    return f"{path}?token={token}"


def open_evidence_link(path: str, token: str | None) -> tuple[Path, str]:
    """
    Resolve a link made by `create_evidence_link` to a file and its media type.
    
    Raises:
        403: No token, an expired or altered one, or one for another file
        404: The file is not on disk
    """
    try:
        claims = jwt.decode(token or "", settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        claims = {}
    
    if claims.get("purpose") != EVIDENCE_LINK_PURPOSE or claims.get("path") != path:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "EVIDENCE_LINK_INVALID", "message": "This link has expired. Reload the page to open the file."}
        )
    
    root = EVIDENCE_STORAGE_DIR.resolve()
    file = (root / path).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "EVIDENCE_FILE_MISSING", "message": "The evidence file is no longer stored"}
        )
    
    return file, EVIDENCE_MEDIA_TYPES.get(file.suffix.lower(), "application/octet-stream")


async def upload_photos(
    assignment_id: UUID,
    photos: list[UploadFile],
    member_id: UUID,
    db: AsyncSession
) -> int:
    """
    Upload photos as evidence for an assignment.
    
    Validates:
    - Assignment exists and belongs to member
    - Assignment is IN_PROGRESS or NEEDS_CHANGES
    - Photo count limit not exceeded
    - File types and sizes are valid
    
    Returns:
    - Number of photos successfully uploaded
    """
    # Validate assignment
    assignment = await _validate_assignment(assignment_id, member_id, db)
    
    # Get default progress update (or create one if needed)
    progress_update = await _get_or_create_progress_update(assignment, db)
    
    # Count existing photos
    result = await db.execute(
        select(Evidence)
        .join(ProgressUpdate)
        .where(
            ProgressUpdate.assignment_id == assignment_id,
            Evidence.evidence_type == EvidenceType.PHOTO.value
        )
    )
    existing_photos = len(result.scalars().all())
    
    # Check photo limit
    if existing_photos + len(photos) > MAX_PHOTOS_PER_ASSIGNMENT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "PHOTO_LIMIT_EXCEEDED",
                "message": f"Maximum {MAX_PHOTOS_PER_ASSIGNMENT} photos allowed per assignment. Current: {existing_photos}"
            }
        )
    
    # Upload each photo
    uploaded_count = 0
    for photo in photos:
        # Validate file type
        if photo.content_type not in ALLOWED_PHOTO_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "code": "UNSUPPORTED_FILE_TYPE",
                    "message": f"Invalid photo type: {photo.content_type}. Allowed: {ALLOWED_PHOTO_TYPES}"
                }
            )
        
        # Read file content
        content = await photo.read()
        file_size = len(content)
        
        # Validate file size
        if file_size > MAX_PHOTO_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={
                    "code": "FILE_TOO_LARGE",
                    "message": f"Photo exceeds {MAX_PHOTO_SIZE_MB}MB limit"
                }
            )
        
        # Generate unique filename
        file_ext = Path(photo.filename or "photo.jpg").suffix
        unique_filename = f"{uuid_lib.uuid4()}{file_ext}"
        file_path = EVIDENCE_STORAGE_DIR / str(assignment_id) / unique_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Create evidence record
        evidence = Evidence(
            id=uuid_lib.uuid4(),
            progress_update_id=progress_update.id,
            evidence_type=EvidenceType.PHOTO.value,
            file_path=str(file_path.relative_to(EVIDENCE_STORAGE_DIR)).replace("\\", "/"),
            file_size_bytes=file_size,
            created_at=datetime.now(timezone.utc)
        )
        db.add(evidence)
        uploaded_count += 1
    
    await db.commit()
    return uploaded_count


async def upload_videos(
    assignment_id: UUID,
    videos: list[UploadFile],
    member_id: UUID,
    db: AsyncSession
) -> int:
    """
    Upload videos as evidence for an assignment.
    
    Validates:
    - Assignment exists and belongs to member
    - Assignment is IN_PROGRESS or NEEDS_CHANGES
    - Video count limit not exceeded
    - File types and sizes are valid
    
    Returns:
    - Number of videos successfully uploaded
    """
    # Validate assignment
    assignment = await _validate_assignment(assignment_id, member_id, db)
    
    # Get default progress update (or create one if needed)
    progress_update = await _get_or_create_progress_update(assignment, db)
    
    # Count existing videos
    result = await db.execute(
        select(Evidence)
        .join(ProgressUpdate)
        .where(
            ProgressUpdate.assignment_id == assignment_id,
            Evidence.evidence_type == EvidenceType.VIDEO.value
        )
    )
    existing_videos = len(result.scalars().all())
    
    # Check video limit
    if existing_videos + len(videos) > MAX_VIDEOS_PER_ASSIGNMENT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "VIDEO_LIMIT_EXCEEDED",
                "message": f"Maximum {MAX_VIDEOS_PER_ASSIGNMENT} videos allowed per assignment. Current: {existing_videos}"
            }
        )
    
    # Upload each video
    uploaded_count = 0
    for video in videos:
        # Validate file type
        if video.content_type not in ALLOWED_VIDEO_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "code": "UNSUPPORTED_FILE_TYPE",
                    "message": f"Invalid video type: {video.content_type}. Allowed: {ALLOWED_VIDEO_TYPES}"
                }
            )
        
        # Read file content
        content = await video.read()
        file_size = len(content)
        
        # Validate file size
        if file_size > MAX_VIDEO_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={
                    "code": "FILE_TOO_LARGE",
                    "message": f"Video exceeds {MAX_VIDEO_SIZE_MB}MB limit"
                }
            )
        
        # Generate unique filename
        file_ext = Path(video.filename or "video.mp4").suffix
        unique_filename = f"{uuid_lib.uuid4()}{file_ext}"
        file_path = EVIDENCE_STORAGE_DIR / str(assignment_id) / unique_filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Create evidence record
        evidence = Evidence(
            id=uuid_lib.uuid4(),
            progress_update_id=progress_update.id,
            evidence_type=EvidenceType.VIDEO.value,
            file_path=str(file_path.relative_to(EVIDENCE_STORAGE_DIR)).replace("\\", "/"),
            file_size_bytes=file_size,
            created_at=datetime.now(timezone.utc)
        )
        db.add(evidence)
        uploaded_count += 1
    
    await db.commit()
    return uploaded_count


async def _validate_assignment(
    assignment_id: UUID,
    member_id: UUID,
    db: AsyncSession
) -> ActivityAssignment:
    """Validate assignment exists, belongs to member, and is in correct status."""
    result = await db.execute(
        select(ActivityAssignment).where(ActivityAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Check ownership
    if assignment.user_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "You can only upload evidence for your own assignments"}
        )
    
    # Check status
    if assignment.status not in (AssignmentStatus.IN_PROGRESS, AssignmentStatus.NEEDS_CHANGES):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATUS",
                "message": f"Evidence can only be uploaded for IN_PROGRESS or NEEDS_CHANGES assignments. Current: {assignment.status.value}"
            }
        )
    
    return assignment


async def _get_or_create_progress_update(
    assignment: ActivityAssignment,
    db: AsyncSession
) -> ProgressUpdate:
    """Get the default progress update for evidence, or create one if none exists."""
    # Try to get existing progress update
    result = await db.execute(
        select(ProgressUpdate)
        .where(ProgressUpdate.assignment_id == assignment.id)
        .order_by(ProgressUpdate.created_at.desc())
        .limit(1)
    )
    progress_update = result.scalar_one_or_none()
    
    if not progress_update:
        # Create a default progress update for evidence
        progress_update = ProgressUpdate(
            id=uuid_lib.uuid4(),
            assignment_id=assignment.id,
            title="Evidence Upload",
            description="Automatically created for evidence storage",
            created_at=datetime.now(timezone.utc)
        )
        db.add(progress_update)
        await db.commit()
        await db.refresh(progress_update)
    
    return progress_update
