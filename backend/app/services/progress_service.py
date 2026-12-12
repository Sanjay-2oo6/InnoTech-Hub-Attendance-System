"""Activity progress service."""

from datetime import datetime, timezone
from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence
from app.schemas.progress import ProgressCreate


async def add_progress(
    assignment_id: UUID,
    data: ProgressCreate,
    member_id: UUID,
    db: AsyncSession
) -> ProgressUpdate:
    """
    Add a progress update to an assignment.
    
    Business rules:
    - Only the assigned member can add progress
    - Assignment must exist and belong to the member
    - Progress updates are append-only
    
    Args:
        assignment_id: Assignment to add progress to
        data: Progress update data
        member_id: Member adding progress
        db: Database session
        
    Returns:
        Created progress update
        
    Raises:
        HTTPException 404: Assignment not found
        HTTPException 403: Not authorized
    """
    # Fetch assignment
    result = await db.execute(
        select(ActivityAssignment).where(ActivityAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Verify member owns this assignment
    if assignment.user_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Not authorized to add progress to this assignment"}
        )
    
    # Create progress update
    now = datetime.now(timezone.utc)
    progress = ProgressUpdate(
        assignment_id=assignment_id,
        title=data.title,
        description=data.description,
        created_at=now
    )
    
    db.add(progress)
    await db.commit()
    await db.refresh(progress)
    
    return progress


async def get_progress_timeline(
    assignment_id: UUID,
    user_id: UUID,
    db: AsyncSession,
    user_role: str = "member"
) -> List[ProgressUpdate]:
    """
    Get progress timeline for an assignment.
    
    Business rules:
    - Member can view their own progress
    - Admin can view progress for any assignment
    
    Args:
        assignment_id: Assignment ID
        user_id: User requesting timeline
        db: Database session
        user_role: That user's role
        
    Returns:
        List of progress updates with evidence
        
    Raises:
        HTTPException 404: Assignment not found
        HTTPException 403: Not authorized
    """
    # Fetch assignment with activity to check ownership
    result = await db.execute(
        select(ActivityAssignment)
        .where(ActivityAssignment.id == assignment_id)
        .options(joinedload(ActivityAssignment.activity))
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Check authorization: the assigned member, or any admin
    if user_role != "admin" and assignment.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Not authorized to view this progress"}
        )
    
    # Fetch progress updates with evidence
    result = await db.execute(
        select(ProgressUpdate)
        .where(ProgressUpdate.assignment_id == assignment_id)
        .options(joinedload(ProgressUpdate.evidence_items))
        .order_by(ProgressUpdate.created_at.asc())
    )
    progress_updates = result.scalars().unique().all()
    
    return progress_updates


async def submit_for_review(
    assignment_id: UUID,
    member_id: UUID,
    db: AsyncSession
) -> ActivityAssignment:
    """
    Submit assignment for review.
    
    Business rules:
    - Only the assigned member can submit
    - Assignment must be IN_PROGRESS, or NEEDS_CHANGES when resubmitting
    - At least one progress update required
    - At least one evidence item required
    - After submission, assignment becomes read-only for member
    
    Args:
        assignment_id: Assignment to submit
        member_id: Member submitting
        db: Database session
        
    Returns:
        Updated assignment
        
    Raises:
        HTTPException 404: Assignment not found
        HTTPException 403: Not authorized
        HTTPException 409: Invalid state for submission
    """
    # Fetch assignment with progress and evidence
    result = await db.execute(
        select(ActivityAssignment)
        .where(ActivityAssignment.id == assignment_id)
        .options(
            joinedload(ActivityAssignment.progress_updates).joinedload(ProgressUpdate.evidence_items)
        )
    )
    assignment = result.scalars().unique().one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Verify member owns assignment
    if assignment.user_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Not authorized to submit this assignment"}
        )
    
    # Verify assignment is in progress
    if assignment.status not in (AssignmentStatus.IN_PROGRESS, AssignmentStatus.NEEDS_CHANGES):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATUS",
                "message": f"Assignment must be IN_PROGRESS to submit. Current status: {assignment.status}"
            }
        )
    
    # Verify at least one progress update
    if not assignment.progress_updates:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "NO_PROGRESS_UPDATES",
                "message": "At least one progress update is required before submission"
            }
        )
    
    # Verify at least one evidence item
    has_evidence = any(
        progress.evidence_items 
        for progress in assignment.progress_updates
    )
    if not has_evidence:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "NO_EVIDENCE",
                "message": "At least one evidence item is required before submission"
            }
        )
    
    # Update assignment status
    now = datetime.now(timezone.utc)
    assignment.status = AssignmentStatus.UNDER_REVIEW
    assignment.submitted_at = now
    assignment.updated_at = now
    
    await db.commit()
    await db.refresh(assignment)
    
    return assignment


async def start_assignment(
    assignment_id: UUID,
    member_id: UUID,
    db: AsyncSession
) -> ActivityAssignment:
    """
    Start an assigned activity.
    
    Business rules:
    - Only the assigned member can start
    - Assignment must be in ASSIGNED status
    - Once started, cannot return to ASSIGNED
    
    Args:
        assignment_id: Assignment to start
        member_id: Member starting
        db: Database session
        
    Returns:
        Updated assignment
        
    Raises:
        HTTPException 404: Assignment not found
        HTTPException 403: Not authorized
        HTTPException 409: Invalid state
    """
    # Fetch assignment
    result = await db.execute(
        select(ActivityAssignment).where(ActivityAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    # Verify member owns assignment
    if assignment.user_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_AUTHORIZED", "message": "Not authorized to start this assignment"}
        )
    
    # Verify assignment is in ASSIGNED status
    if assignment.status != AssignmentStatus.ASSIGNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATUS",
                "message": f"Assignment must be ASSIGNED to start. Current status: {assignment.status}"
            }
        )
    
    # Update assignment
    now = datetime.now(timezone.utc)
    assignment.status = AssignmentStatus.IN_PROGRESS
    assignment.started_at = now
    assignment.updated_at = now
    
    await db.commit()
    await db.refresh(assignment)
    
    return assignment
