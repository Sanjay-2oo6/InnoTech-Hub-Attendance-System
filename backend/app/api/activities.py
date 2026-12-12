"""Activity API routes."""

from uuid import UUID
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.schemas.activity import ActivityCancel, ActivityCreate, ActivityRead, ActivityUpdate
from app.services import activity_service

router = APIRouter()


@router.post("", response_model=ActivityRead, status_code=201)
async def create_activity(
    data: ActivityCreate,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create a new activity (admin only)."""
    activity = await activity_service.create_activity(data, current_user.id, db)
    return activity


@router.get("", response_model=List[ActivityRead])
async def list_activities(
    session_id: Optional[UUID] = Query(None),
    search: Optional[str] = Query(None, description="Fuzzy search on activity title and description"),
    title: Optional[str] = Query(None, description="Deprecated: use search instead"),
    category: Optional[str] = Query(None, description="Exact match on category"),
    priority: Optional[str] = Query(None, description="Exact match on priority (HIGH, MEDIUM, LOW, CRITICAL)"),
    status: Optional[str] = Query(None, description="Exact match on status (DRAFT, PUBLISHED, CANCELLED, ARCHIVED)"),
    assigned_member: Optional[UUID] = Query(None, description="Filter by assigned member"),
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List activities (role-based filtering with optional search/filter parameters)."""
    # Support both 'search' (new) and 'title' (deprecated) parameters
    search_term = search or title
    
    activities = await activity_service.list_activities(
        db, 
        current_user.id, 
        current_user.role, 
        session_id=session_id,
        title=search_term,
        category=category,
        priority=priority,
        status=status,
        assigned_member=assigned_member
    )
    return activities


@router.get("/{activity_id}", response_model=ActivityRead)
async def get_activity(
    activity_id: UUID,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get activity by ID."""
    activity = await activity_service.get_activity(activity_id, db)
    return activity


@router.patch("/{activity_id}", response_model=ActivityRead)
async def update_activity(
    activity_id: UUID,
    data: ActivityUpdate,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Edit a draft activity (admin only). Published activities are fixed."""
    activity = await activity_service.update_activity(activity_id, data, current_user.id, db)
    return activity


@router.post("/{activity_id}/publish", response_model=ActivityRead)
async def publish_activity(
    activity_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Publish activity (DRAFT ? PUBLISHED)."""
    activity = await activity_service.publish_activity(activity_id, current_user.id, db)
    return activity


@router.post("/{activity_id}/cancel", response_model=ActivityRead)
async def cancel_activity(
    activity_id: UUID,
    data: Optional[ActivityCancel] = None,
    reason: str = Query("", description="Cancellation reason, when not sent in the body"),
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Cancel activity."""
    activity = await activity_service.cancel_activity(
        activity_id, current_user.id, (data.reason if data else "") or reason, db
    )
    return activity


@router.post("/{activity_id}/archive", response_model=ActivityRead)
async def archive_activity(
    activity_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Archive activity."""
    activity = await activity_service.archive_activity(activity_id, current_user.id, db)
    return activity


@router.post("/{activity_id}/duplicate", response_model=ActivityRead, status_code=201)
async def duplicate_activity(
    activity_id: UUID,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Duplicate an activity (admin only)."""
    activity = await activity_service.duplicate_activity(activity_id, current_user.id, db)
    return activity


@router.post("/{activity_id}/choose", status_code=201)
async def choose_activity(
    activity_id: UUID,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Member self-assigns to a published activity (member only).
    
    Authorization: Member role only (admin forbidden).
    Returns created ActivityAssignment.
    """
    from app.models.user import User
    from app.schemas.activity_assignment import AssignmentRead
    
    # Verify member role
    if current_user.role != "member":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "INSUFFICIENT_PERMISSIONS", "message": "Only members can choose activities"}
        )
    
    assignment = await activity_service.choose_activity(activity_id, current_user.id, db)
    
    # Return ActivityAssignment in same format as admin assignment
    return {
        "id": assignment.id,
        "activity_id": assignment.activity_id,
        "user_id": assignment.user_id,
        "assigned_by": assignment.assigned_by,
        "status": assignment.status.value,
        "started_at": assignment.started_at,
        "submitted_at": assignment.submitted_at,
        "verified_at": assignment.verified_at,
        "created_at": assignment.created_at,
        "updated_at": assignment.updated_at
    }
