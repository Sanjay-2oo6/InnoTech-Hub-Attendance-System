"""Activity progress API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.progress import ProgressCreate, ProgressRead, ProgressTimelineItem
from app.services import evidence_service, progress_service

router = APIRouter()


@router.post(
    "/assignments/{assignment_id}/start",
    response_model=dict,
    status_code=200
)
async def start_assignment(
    assignment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Start an assigned activity.
    
    Only the assigned member can start the activity.
    Assignment must be in ASSIGNED status.
    """
    assignment = await progress_service.start_assignment(
        assignment_id=assignment_id,
        member_id=current_user.id,
        db=db
    )
    
    return {
        "success": True,
        "message": "Activity started successfully.",
        "data": {
            "assignment_id": str(assignment.id),
            "status": assignment.status.value,
            "started_at": assignment.started_at.isoformat() if assignment.started_at else None
        }
    }


@router.post(
    "/assignments/{assignment_id}/progress",
    response_model=dict,
    status_code=201
)
async def add_progress(
    assignment_id: UUID,
    data: ProgressCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a progress update to an activity.
    
    Only the assigned member can add progress updates.
    Progress updates are recorded chronologically.
    """
    progress = await progress_service.add_progress(
        assignment_id=assignment_id,
        data=data,
        member_id=current_user.id,
        db=db
    )
    
    return {
        "success": True,
        "message": "Progress update recorded successfully.",
        "data": {
            "progress_id": str(progress.id)
        }
    }


@router.get(
    "/assignments/{assignment_id}/progress",
    response_model=dict
)
async def get_progress_timeline(
    assignment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve the complete progress timeline.
    
    Members can view their own progress.
    Admins can view progress for any assignment.
    """
    progress_updates = await progress_service.get_progress_timeline(
        assignment_id=assignment_id,
        user_id=current_user.id,
        db=db,
        user_role=current_user.role
    )
    
    # Format response
    items = [
        {
            "progress_id": str(progress.id),
            "title": progress.title,
            "description": progress.description,
            "created_at": progress.created_at.isoformat()
        }
        for progress in progress_updates
    ]
    
    return {
        "success": True,
        "message": "Progress timeline retrieved successfully.",
        "data": {
            "items": items
        }
    }


@router.post(
    "/assignments/{assignment_id}/submit",
    response_model=dict,
    status_code=200
)
async def submit_for_review(
    assignment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Submit the completed activity for review.
    
    Activity must be IN_PROGRESS.
    At least one progress update is required.
    At least one evidence item is required.
    Only the assigned member can submit.
    """
    assignment = await progress_service.submit_for_review(
        assignment_id=assignment_id,
        member_id=current_user.id,
        db=db
    )
    
    return {
        "success": True,
        "message": "Activity submitted successfully.",
        "data": {
            "assignment_id": str(assignment.id),
            "status": assignment.status.value,
            "submitted_at": assignment.submitted_at.isoformat() if assignment.submitted_at else None
        }
    }


@router.post(
    "/assignments/{assignment_id}/photos",
    response_model=dict,
    status_code=201
)
async def upload_photos(
    assignment_id: UUID,
    photos: list[UploadFile] = File(..., description="Photo files"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload live-captured photos as evidence.
    
    Contract: POST /assignments/{assignmentId}/photos
    Only the assigned member can upload evidence.
    Maximum of 10 photos per assignment.
    """
    from fastapi import UploadFile, File, HTTPException, status as http_status
    from app.services import evidence_service
    
    # Upload photos via evidence service
    try:
        uploaded_count = await evidence_service.upload_photos(
            assignment_id=assignment_id,
            photos=photos,
            member_id=current_user.id,
            db=db
        )
        
        return {
            "success": True,
            "message": "Photos uploaded successfully.",
            "data": {
                "uploaded": uploaded_count
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "UPLOAD_FAILED",
                "message": f"Photo upload failed: {str(e)}"
            }
        )


@router.post(
    "/assignments/{assignment_id}/videos",
    response_model=dict,
    status_code=201
)
async def upload_videos(
    assignment_id: UUID,
    videos: list[UploadFile] = File(..., description="Video files"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload live-captured videos as evidence.
    
    Contract: POST /assignments/{assignmentId}/videos
    Only live camera recording is permitted.
    Maximum of 2 videos per activity.
    Each video must not exceed 1 minute.
    """
    from fastapi import UploadFile, File, HTTPException, status as http_status
    from app.services import evidence_service
    
    # Upload videos via evidence service
    try:
        uploaded_count = await evidence_service.upload_videos(
            assignment_id=assignment_id,
            videos=videos,
            member_id=current_user.id,
            db=db
        )
        
        return {
            "success": True,
            "message": "Videos uploaded successfully.",
            "data": {
                "uploaded": uploaded_count
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "UPLOAD_FAILED",
                "message": f"Video upload failed: {str(e)}"
            }
        )


@router.get(
    "/assignments/{assignment_id}/evidence",
    response_model=dict
)
async def get_evidence(
    assignment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve all evidence associated with an assignment.
    
    Contract: GET /assignments/{assignmentId}/evidence
    
    Open to the assigned member and to admins. Each `url` is a path under
    /storage/evidence/ with a token that works for one hour.
    """
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload
    from app.models.activity_assignment import ActivityAssignment
    from app.models.progress_update import ProgressUpdate
    from fastapi import HTTPException, status as http_status
    
    # Fetch assignment with evidence
    result = await db.execute(
        select(ActivityAssignment)
        .where(ActivityAssignment.id == assignment_id)
        .options(
            joinedload(ActivityAssignment.progress_updates).joinedload(ProgressUpdate.evidence_items)
        )
    )
    assignment = result.unique().scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Check authorization
    if current_user.role != "admin" and assignment.user_id != current_user.id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Not authorized to view this evidence"}
        )
    
    # Collect all evidence from all progress updates
    photos = []
    videos = []
    
    for progress in assignment.progress_updates:
        for evidence in sorted(progress.evidence_items, key=lambda e: e.created_at):
            # Determine MIME type based on evidence type
            mime_type = "image/jpeg" if str(evidence.evidence_type) == "PHOTO" else "video/mp4"
            
            evidence_item = {
                "id": str(evidence.id),
                "url": evidence_service.create_evidence_link(evidence.file_path),
                "file_size_bytes": evidence.file_size_bytes,
                "mime_type": mime_type,
                "captured_at": evidence.created_at.isoformat()
            }
            
            if str(evidence.evidence_type) == "PHOTO":
                photos.append(evidence_item)
            elif str(evidence.evidence_type) == "VIDEO":
                evidence_item["duration_seconds"] = evidence.duration_seconds
                videos.append(evidence_item)
    
    return {
        "success": True,
        "message": "Evidence retrieved successfully.",
        "data": {
            "photos": photos,
            "videos": videos
        }
    }


@router.get("/storage/evidence/{file_path:path}")
async def get_evidence_file(
    file_path: str,
    token: str | None = Query(None, description="Token from the evidence list")
):
    """Open one evidence file, using a link from GET /assignments/{id}/evidence."""
    file, media_type = evidence_service.open_evidence_link(file_path, token)
    return FileResponse(
        file,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}
    )


@router.delete(
    "/evidence/{evidence_id}",
    response_model=dict
)
async def delete_evidence(
    evidence_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete evidence before activity submission.
    
    Contract: DELETE /evidence/{evidenceId}
    Only the member who uploaded the evidence may delete it.
    Evidence may only be deleted before the activity is submitted for review.
    """
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload
    from app.models.evidence import Evidence
    from app.models.progress_update import ProgressUpdate
    from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
    from fastapi import HTTPException, status as http_status
    
    # Fetch evidence with related assignment
    result = await db.execute(
        select(Evidence)
        .where(Evidence.id == evidence_id)
        .options(
            joinedload(Evidence.progress_update).joinedload(ProgressUpdate.assignment)
        )
    )
    evidence = result.unique().scalar_one_or_none()
    
    if not evidence:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"code": "EVIDENCE_NOT_FOUND", "message": "Evidence not found"}
        )
    
    assignment = evidence.progress_update.assignment
    
    # Check authorization
    if assignment.user_id != current_user.id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Only the uploader may delete evidence"}
        )
    
    # Check if already submitted
    if assignment.status != AssignmentStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "EVIDENCE_LOCKED",
                "message": "Evidence cannot be deleted after submission"
            }
        )
    
    # Delete evidence
    await db.delete(evidence)
    await db.commit()
    
    return {
        "success": True,
        "message": "Evidence deleted successfully."
    }
