"""Activity Review Service."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import joinedload
from fastapi import HTTPException, status

from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.review import Review, ReviewDecision
from app.models.activity import Activity
from app.models.user import User
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence


async def get_pending_reviews(db: AsyncSession) -> list[dict]:
    """
    Get all assignments awaiting review.
    
    Returns assignments in UNDER_REVIEW status ordered by submission time.
    """
    result = await db.execute(
        select(ActivityAssignment)
        .filter(ActivityAssignment.status == AssignmentStatus.UNDER_REVIEW)
        .options(
            joinedload(ActivityAssignment.activity),
            joinedload(ActivityAssignment.member)
        )
        .order_by(ActivityAssignment.submitted_at)
    )
    assignments = result.unique().scalars().all()
    
    return [
        {
            "assignment_id": str(assignment.id),
            "activity_title": assignment.activity.title,
            "member_name": assignment.member.full_name,
            "submitted_at": assignment.submitted_at,
            "priority": "NORMAL"
        }
        for assignment in assignments
    ]


async def get_review_details(db: AsyncSession, assignment_id: UUID) -> dict:
    """
    Get detailed review information for an assignment.
    
    Args:
        db: Database session
        assignment_id: ID of the assignment to review
        
    Returns:
        Complete submission details including progress and evidence
        
    Raises:
        HTTPException: If assignment not found or not in review
    """
    result = await db.execute(
        select(ActivityAssignment)
        .filter(ActivityAssignment.id == assignment_id)
        .options(
            joinedload(ActivityAssignment.activity),
            joinedload(ActivityAssignment.progress_updates)
            .joinedload(ProgressUpdate.evidence_items)
        )
    )
    assignment = result.unique().scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    if assignment.status != AssignmentStatus.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_STATUS", "message": "Assignment is not under review"}
        )
    
    # Build progress timeline with evidence
    progress_timeline = []
    for update in assignment.progress_updates:
        progress_timeline.append({
            "id": str(update.id),
            "title": update.title,
            "description": update.description,
            "created_at": update.created_at,
            "evidence": [
                {
                    "id": str(ev.id),
                    "evidence_type": ev.evidence_type,
                    "file_path": ev.file_path,
                    "captured_latitude": ev.captured_latitude,
                    "captured_longitude": ev.captured_longitude,
                    "created_at": ev.created_at
                }
                for ev in update.evidence_items
            ]
        })
    
    return {
        "assignment_id": str(assignment.id),
        "activity": {
            "title": assignment.activity.title,
            "category": assignment.activity.category
        },
        "progress_updates": progress_timeline,
        "evidence": [],  # Flattened evidence list if needed
        "submitted_at": assignment.submitted_at
    }


async def verify_activity(
    db: AsyncSession,
    assignment_id: UUID,
    reviewer_id: UUID,
    remarks: Optional[str] = None
) -> ActivityAssignment:
    """
    Verify a completed activity.
    
    Args:
        db: Database session
        assignment_id: ID of the assignment to verify
        reviewer_id: ID of the administrator performing the review
        remarks: Optional verification remarks
        
    Returns:
        Updated assignment with VERIFIED status
        
    Raises:
        HTTPException: If assignment not found or not in review state
    """
    result = await db.execute(
        select(ActivityAssignment)
        .filter(ActivityAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    if assignment.status != AssignmentStatus.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_STATUS", "message": "Assignment must be in UNDER_REVIEW status"}
        )
    
    # Create review record
    review = Review(
        assignment_id=assignment_id,
        reviewer_id=reviewer_id,
        decision=ReviewDecision.VERIFIED,
        remarks=remarks,
        reviewed_at=datetime.now(timezone.utc)
    )
    db.add(review)
    
    # Update assignment status
    assignment.status = AssignmentStatus.VERIFIED
    assignment.verified_at = datetime.now(timezone.utc)
    assignment.updated_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(assignment)
    
    return assignment


async def request_changes(
    db: AsyncSession,
    assignment_id: UUID,
    reviewer_id: UUID,
    remarks: str
) -> ActivityAssignment:
    """
    Request changes to a submitted activity.
    
    Args:
        db: Database session
        assignment_id: ID of the assignment requiring changes
        reviewer_id: ID of the administrator performing the review
        remarks: Mandatory remarks explaining required changes
        
    Returns:
        Updated assignment with NEEDS_CHANGES status
        
    Raises:
        HTTPException: If assignment not found, not in review, or remarks missing
    """
    if not remarks or not remarks.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "MISSING_REMARKS", "message": "Remarks are mandatory when requesting changes"}
        )
    
    result = await db.execute(
        select(ActivityAssignment)
        .filter(ActivityAssignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Assignment not found"}
        )
    
    if assignment.status != AssignmentStatus.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_STATUS", "message": "Assignment must be in UNDER_REVIEW status"}
        )
    
    # Create review record
    review = Review(
        assignment_id=assignment_id,
        reviewer_id=reviewer_id,
        decision=ReviewDecision.NEEDS_CHANGES,
        remarks=remarks,
        reviewed_at=datetime.now(timezone.utc)
    )
    db.add(review)
    
    # Back to the member, who sees the remarks and can resubmit
    assignment.status = AssignmentStatus.NEEDS_CHANGES
    assignment.submitted_at = None  # Clear submission timestamp
    assignment.updated_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(assignment)
    
    return assignment


async def get_review_history(
    db: AsyncSession,
    reviewer_id: Optional[UUID] = None,
    member_id: Optional[UUID] = None,
    decision: Optional[ReviewDecision] = None
) -> list[dict]:
    """
    Get review history with optional filters.
    
    Args:
        db: Database session
        reviewer_id: Filter by reviewer
        member_id: Filter by member
        decision: Filter by review decision
        
    Returns:
        List of completed reviews
    """
    query = (
        select(Review)
        .join(ActivityAssignment, Review.assignment_id == ActivityAssignment.id)
        .join(User, ActivityAssignment.user_id == User.id)
        .options(
            joinedload(Review.assignment).joinedload(ActivityAssignment.member),
            joinedload(Review.reviewer)
        )
    )
    
    # Apply filters
    if reviewer_id:
        query = query.filter(Review.reviewer_id == reviewer_id)
    
    if member_id:
        query = query.filter(ActivityAssignment.user_id == member_id)
    
    if decision:
        query = query.filter(Review.decision == decision)
    
    result = await db.execute(query.order_by(desc(Review.reviewed_at)))
    reviews = result.unique().scalars().all()
    
    return [
        {
            "assignment_id": str(review.assignment_id),
            "member_name": review.assignment.member.full_name,
            "review_status": review.decision.value,
            "reviewed_at": review.reviewed_at,
            "reviewer_name": review.reviewer.full_name if review.reviewer else None
        }
        for review in reviews
    ]
