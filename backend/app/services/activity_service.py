"""Activity service - business logic for activity management with M21 audit logging."""

from uuid import UUID
from typing import Optional, List
from datetime import date, datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.models.session import Session
from app.schemas.activity import ActivityCreate


def _check_schedule(start_date: Optional[date], due_date: Optional[date]) -> None:
    """Reject a due date that falls before the start date."""
    if start_date and due_date and due_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_SCHEDULE", "message": "The due date cannot be before the start date"}
        )


async def create_activity(
    data: ActivityCreate,
    admin_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Create a new activity (admin only) with M21 audit logging.
    
    Args:
        data: Activity creation data
        admin_id: Admin user ID
        db: Database session
        
    Returns:
        Created Activity object
        
    Raises:
        404: Session not found if session_id provided but doesn't exist
    """
    # Validate optional session_id
    if data.session_id is not None:
        result = await db.execute(select(Session).where(Session.id == data.session_id))
        session = result.scalar_one_or_none()
        
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "SESSION_NOT_FOUND", "message": "Session not found"}
            )
    
    _check_schedule(data.start_date, data.due_date)
    
    # Create activity with DRAFT status
    activity = Activity(
        session_id=data.session_id,
        title=data.title,
        description=data.description,
        category=data.category,
        priority=ActivityPriority[data.priority],
        start_date=data.start_date,
        due_date=data.due_date,
        estimated_hours=data.estimated_hours,
        instructions=data.instructions,
        status=ActivityStatus.DRAFT,
        created_by=admin_id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    # Persist to database
    db.add(activity)
    await db.flush()
    
    # M21: Audit activity creation
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.ACTIVITY_ASSIGNED,  # Using closest available type
            title="Activity Created",
            description=f"Created activity '{activity.title}' in DRAFT status",
            extra_data={
                "activity_id": str(activity.id),
                "title": activity.title,
                "category": activity.category,
                "priority": activity.priority.value,
                "status": activity.status.value,
                "session_id": str(activity.session_id) if activity.session_id else None
            },
            new_values={
                "title": activity.title,
                "description": activity.description,
                "category": activity.category,
                "priority": activity.priority.value,
                "status": activity.status.value
            },
            actor_id=admin_id,
            retention_days=365
        )
    except Exception:
        # Don't let audit failure prevent activity creation
        pass
    
    await db.commit()
    
    return await get_activity(activity.id, db)


async def get_activity(
    activity_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Get activity by ID.
    
    Args:
        activity_id: Activity ID
        db: Database session
        
    Returns:
        Activity object with assignment_count populated
        
    Raises:
        404: Activity not found
    """
    from sqlalchemy import func, select as sql_select
    from app.models.activity_assignment import ActivityAssignment
    
    result = await db.execute(
        select(Activity).where(Activity.id == activity_id).options(selectinload(Activity.creator))
    )
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    activity.created_by_name = activity.creator.full_name if activity.creator else None
    
    # Populate assignment_count
    count_query = sql_select(func.count()).select_from(ActivityAssignment).where(
        ActivityAssignment.activity_id == activity.id
    )
    count_result = await db.execute(count_query)
    activity.assignment_count = count_result.scalar() or 0
    
    # Populate session_title
    if activity.session_id is not None:
        session_result = await db.execute(select(Session).where(Session.id == activity.session_id))
        session = session_result.scalar_one_or_none()
        if session:
            activity.session_title = session.title
        else:
            activity.session_title = None
    else:
        activity.session_title = None
    
    return activity


async def update_activity(
    activity_id: UUID,
    update_data,
    admin_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Update activity fields (admin only) with M21 audit logging.
    
    Any admin can update, but only while the activity is a draft: once it is
    published, members have seen its terms and may be working to them.
    Status is never changed by this method.
    Updates only provided fields (others remain unchanged).
    
    Args:
        activity_id: Activity ID to update
        update_data: ActivityUpdate object with fields to update
        admin_id: Admin user ID performing the update
        db: Database session
        
    Returns:
        Updated Activity object
        
    Raises:
        404: Activity not found
        409: Activity is published, cancelled or archived
    """
    # Get activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Check status - cannot update cancelled or archived activities
    if activity.status == ActivityStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ACTIVITY_CANCELLED", "message": "Cannot update cancelled activity"}
        )
    
    if activity.status == ActivityStatus.ARCHIVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ACTIVITY_ARCHIVED", "message": "Cannot update archived activity"}
        )
    
    if activity.status != ActivityStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ACTIVITY_PUBLISHED", "message": "Only draft activities can be edited"}
        )
    
    # Update fields if provided in update_data
    previous_values = {}
    new_values = {}
    
    if update_data.title is not None and activity.title != update_data.title:
        previous_values["title"] = activity.title
        new_values["title"] = update_data.title
        activity.title = update_data.title
    
    if update_data.description is not None and activity.description != update_data.description:
        previous_values["description"] = activity.description
        new_values["description"] = update_data.description
        activity.description = update_data.description
    
    if update_data.category is not None and activity.category != update_data.category:
        previous_values["category"] = activity.category
        new_values["category"] = update_data.category
        activity.category = update_data.category
    
    if update_data.priority is not None and activity.priority.value != update_data.priority:
        previous_values["priority"] = activity.priority.value
        new_values["priority"] = update_data.priority
        activity.priority = ActivityPriority(update_data.priority)
    
    # These are optional on an activity, so an explicit null clears them
    for field in ("start_date", "due_date", "estimated_hours", "instructions"):
        value, current = getattr(update_data, field), getattr(activity, field)
        if field in update_data.model_fields_set and value != current:
            previous_values[field] = str(current) if isinstance(current, date) else current
            new_values[field] = str(value) if isinstance(value, date) else value
            setattr(activity, field, value)
    _check_schedule(activity.start_date, activity.due_date)
    
    # Commit changes
    db.add(activity)
    await db.flush()
    
    # M21: Record audit log if any changes were made
    if previous_values or new_values:
        from app.services.audit_log_service import record_event
        from app.models.activity_history import HistoryCategory, ActivityType
        
        try:
            await record_event(
                db=db,
                user_id=admin_id,
                category=HistoryCategory.ADMIN,
                activity_type=ActivityType.ACTIVITY_UPDATED,
                title="Activity Updated",
                description=f"Updated activity '{activity.title}'",
                extra_data={"activity_id": str(activity_id)},
                previous_values=previous_values if previous_values else None,
                new_values=new_values if new_values else None,
                actor_id=admin_id,
                retention_days=730
            )
        except Exception:
            # Don't let audit failure prevent the update
            pass
    
    await db.commit()
    
    return await get_activity(activity.id, db)


async def list_activities(
    db: AsyncSession,
    user_id: UUID,
    user_role: str,
    session_id: Optional[UUID] = None,
    title: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    assigned_member: Optional[UUID] = None
) -> List[Activity]:
    """
    List activities (filtered by role and optional search/filter parameters).
    
    Supports FR-60-63: Search and filtering capabilities
    - title: Fuzzy search on activity title
    - category: Exact match on category
    - priority: Exact match on priority (HIGH, MEDIUM, LOW, CRITICAL)
    - status: Exact match on status (DRAFT, PUBLISHED, CANCELLED, ARCHIVED)
    - assigned_member: Filter by assigned member
    - session_id: Filter by session (existing)
    
    Args:
        db: Database session
        user_id: User ID
        user_role: User role ("admin" or "member")
        session_id: Optional session filter
        title: Optional title search (case-insensitive fuzzy)
        category: Optional category filter
        priority: Optional priority filter
        status: Optional status filter
        assigned_member: Optional assigned member filter
        
    Returns:
        List of Activity objects with assignment_count populated
    """
    from app.models.activity_assignment import ActivityAssignment
    from sqlalchemy import func
    
    # Build base query
    query = select(Activity)
    
    # Apply role-based filtering. Admins share one workspace, so an admin sees
    # every activity whoever created it.
    if user_role == "member":
        # Member sees only assigned activities
        # Join with activity_assignments to get assigned activities
        query = (
            select(Activity)
            .join(ActivityAssignment, ActivityAssignment.activity_id == Activity.id)
            .where(ActivityAssignment.user_id == user_id)
        )
    
    # Apply optional session filter
    if session_id is not None:
        query = query.where(Activity.session_id == session_id)
    
    # FR-60-63: Apply search/filter parameters
    
    # Title filter: case-insensitive fuzzy search on title and description
    if title is not None:
        # Use ILIKE for case-insensitive partial match on both title and description
        query = query.where(or_(Activity.title.ilike(f"%{title}%"), Activity.description.ilike(f"%{title}%")))
    
    # Category filter: exact match
    if category is not None:
        query = query.where(Activity.category == category)
    
    # Priority filter: exact match
    if priority is not None:
        try:
            priority_enum = ActivityPriority[priority.upper()]
            query = query.where(Activity.priority == priority_enum)
        except KeyError:
            # Invalid priority value - return empty results
            return []
    
    # Status filter: exact match
    if status is not None:
        try:
            status_enum = ActivityStatus[status.upper()]
            query = query.where(Activity.status == status_enum)
        except KeyError:
            # Invalid status value - return empty results
            return []
    
    # Assigned member filter: check if member is assigned to the activity
    if assigned_member is not None:
        query = (
            query.join(ActivityAssignment, ActivityAssignment.activity_id == Activity.id, isouter=False)
            .where(ActivityAssignment.user_id == assigned_member)
            .distinct()
        )
    
    # Order by creation date (newest first)
    query = query.options(selectinload(Activity.creator)).order_by(Activity.created_at.desc())
    
    # Execute query
    result = await db.execute(query)
    activities = result.scalars().all()
    
    # Populate assignment_count and session_title for each activity
    for activity in activities:
        activity.created_by_name = activity.creator.full_name if activity.creator else None
        
        # Load session title if activity has session_id
        if activity.session_id:
            session_result = await db.execute(select(Session).where(Session.id == activity.session_id))
            session = session_result.scalar_one_or_none()
            if session:
                activity.session_title = session.title
            else:
                activity.session_title = None
        else:
            activity.session_title = None
        
        count_query = select(func.count()).select_from(ActivityAssignment).where(
            ActivityAssignment.activity_id == activity.id
        )
        count_result = await db.execute(count_query)
        activity.assignment_count = count_result.scalar() or 0
    
    return list(activities)


async def publish_activity(
    activity_id: UUID,
    admin_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Publish an activity (DRAFT ? PUBLISHED) with M21 audit logging.
    
    Args:
        activity_id: Activity ID
        admin_id: Admin user ID
        db: Database session
        
    Returns:
        Updated Activity object
        
    Raises:
        404: Activity not found
        409: Invalid state transition
    """
    # Fetch activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Validate state transition
    if activity.status != ActivityStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE_TRANSITION", "message": "Only DRAFT activities can be published"}
        )
    
    # Capture previous status
    previous_status = activity.status.value
    
    # Update status
    activity.status = ActivityStatus.PUBLISHED
    activity.updated_at = datetime.now(timezone.utc)
    
    # Persist changes
    await db.flush()
    
    # M21: Audit publication
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.ACTIVITY_UPDATED,
            title="Activity Published",
            description=f"Published activity '{activity.title}'",
            extra_data={
                "activity_id": str(activity.id),
                "title": activity.title
            },
            previous_values={"status": previous_status},
            new_values={"status": activity.status.value},
            actor_id=admin_id,
            retention_days=365
        )
    except Exception:
        pass
    
    await db.commit()
    
    return await get_activity(activity.id, db)


async def cancel_activity(
    activity_id: UUID,
    admin_id: UUID,
    reason: str,
    db: AsyncSession
) -> Activity:
    """
    Cancel an activity with M21 audit logging.
    
    Args:
        activity_id: Activity ID
        admin_id: Admin user ID
        reason: Cancellation reason
        db: Database session
        
    Returns:
        Updated Activity object
        
    Raises:
        404: Activity not found
        409: Invalid state transition
    """
    # Fetch activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Validate state transition
    if activity.status in [ActivityStatus.CANCELLED, ActivityStatus.ARCHIVED]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE_TRANSITION", "message": "Cannot cancel already cancelled or archived activity"}
        )
    
    # Capture previous status
    previous_status = activity.status.value
    
    # Update status
    activity.status = ActivityStatus.CANCELLED
    activity.cancelled_by = admin_id
    activity.cancelled_reason = reason
    activity.cancelled_at = datetime.now(timezone.utc)
    activity.updated_at = datetime.now(timezone.utc)
    
    # Persist changes
    await db.flush()
    
    # M21: Audit cancellation
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.ACTIVITY_UPDATED,
            title="Activity Cancelled",
            description=f"Cancelled activity '{activity.title}': {reason}",
            extra_data={
                "activity_id": str(activity.id),
                "title": activity.title,
                "reason": reason
            },
            previous_values={"status": previous_status},
            new_values={
                "status": activity.status.value,
                "cancelled_reason": reason
            },
            actor_id=admin_id,
            retention_days=730  # Longer retention for cancellations
        )
    except Exception:
        pass
    
    await db.commit()
    
    return await get_activity(activity.id, db)


async def archive_activity(
    activity_id: UUID,
    admin_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Archive an activity with M21 audit logging.
    
    Args:
        activity_id: Activity ID
        admin_id: Admin user ID
        db: Database session
        
    Returns:
        Updated Activity object
        
    Raises:
        404: Activity not found
        409: Invalid state transition
    """
    # Fetch activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Validate state transition
    if activity.status == ActivityStatus.ARCHIVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE_TRANSITION", "message": "Activity already archived"}
        )
    
    # Capture previous status
    previous_status = activity.status.value
    
    # Update status
    activity.status = ActivityStatus.ARCHIVED
    activity.archived_at = datetime.now(timezone.utc)
    activity.updated_at = datetime.now(timezone.utc)
    
    # Persist changes
    await db.flush()
    
    # M21: Audit archival
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.ACTIVITY_UPDATED,
            title="Activity Archived",
            description=f"Archived activity '{activity.title}'",
            extra_data={
                "activity_id": str(activity.id),
                "title": activity.title
            },
            previous_values={"status": previous_status},
            new_values={"status": activity.status.value},
            actor_id=admin_id,
            retention_days=365
        )
    except Exception:
        pass
    
    await db.commit()
    
    return await get_activity(activity.id, db)


async def duplicate_activity(
    activity_id: UUID,
    admin_id: UUID,
    db: AsyncSession
) -> Activity:
    """
    Duplicate an activity by creating a copy with a new ID, with M21 audit logging.
    
    Creates a new activity copying only the core fields (title, description,
    category, priority, schedule, estimate, instructions, session_id).
    Does NOT copy: assignments, evidence,
    progress, reviews, notifications, history, status, or metadata.
    
    The new activity always starts as DRAFT with a new ID.
    
    Args:
        activity_id: Original activity ID to duplicate
        admin_id: Admin user ID (becomes creator of the duplicate)
        db: Database session
        
    Returns:
        Newly created Activity object
        
    Raises:
        404: Original activity not found
    """
    # Fetch original activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    original = result.scalar_one_or_none()
    
    if not original:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Create duplicate with NEW ID and DRAFT status
    duplicate = Activity(
        session_id=original.session_id,  # Copy session association
        title=f"{original.title} (Copy)",  # Indicate it's a copy
        description=original.description,  # Copy description
        category=original.category,  # Copy category
        priority=original.priority,  # Copy priority
        start_date=original.start_date,  # Copy schedule
        due_date=original.due_date,
        estimated_hours=original.estimated_hours,  # Copy estimate
        instructions=original.instructions,  # Copy instructions
        status=ActivityStatus.DRAFT,  # Always start as DRAFT
        created_by=admin_id,  # Current admin is creator
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
        # Do NOT copy: cancelled fields, archived fields, assignments, etc.
    )
    
    # Persist to database
    db.add(duplicate)
    await db.flush()
    
    # M21: Audit duplication
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.ACTIVITY_ASSIGNED,
            title="Activity Duplicated",
            description=f"Duplicated activity '{original.title}' to '{duplicate.title}'",
            extra_data={
                "original_activity_id": str(activity_id),
                "new_activity_id": str(duplicate.id),
                "original_title": original.title,
                "new_title": duplicate.title
            },
            new_values={
                "title": duplicate.title,
                "description": duplicate.description,
                "category": duplicate.category,
                "priority": duplicate.priority.value,
                "status": duplicate.status.value
            },
            actor_id=admin_id,
            retention_days=365
        )
    except Exception:
        pass
    
    await db.commit()
    
    return await get_activity(duplicate.id, db)


async def choose_activity(
    activity_id: UUID,
    member_id: UUID,
    db: AsyncSession
):
    """
    Member self-assigns to a published activity (member only) with M21 audit logging.
    
    Business rules:
    - Activity must exist
    - Activity status must be PUBLISHED
    - Activity must belong to a session (session_id not null)
    - Member must not already have an assignment for this activity
    - Creates ActivityAssignment with assigned_by = member_id (self-assignment)
    
    Args:
        activity_id: Activity ID to choose
        member_id: Member user ID (from JWT)
        db: Database session
        
    Returns:
        Created ActivityAssignment object
        
    Raises:
        404: Activity not found
        409: Activity not published, no session, or already assigned
    """
    from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
    
    # Fetch activity
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ACTIVITY_NOT_FOUND", "message": "Activity not found"}
        )
    
    # Verify activity is published
    if activity.status != ActivityStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ACTIVITY_NOT_PUBLISHED", "message": "Only published activities can be chosen"}
        )
    
    # Verify activity belongs to a session
    if activity.session_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ACTIVITY_NOT_IN_SESSION", "message": "Activity must belong to a session"}
        )
    
    # Check for existing assignment (duplicate prevention)
    result = await db.execute(
        select(ActivityAssignment).where(
            ActivityAssignment.activity_id == activity_id,
            ActivityAssignment.user_id == member_id
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ALREADY_ASSIGNED", "message": "You are already assigned to this activity"}
        )
    
    # Create self-assignment
    assignment = ActivityAssignment(
        activity_id=activity_id,
        user_id=member_id,
        assigned_by=member_id,  # Member assigns themselves
        status=AssignmentStatus.ASSIGNED,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    db.add(assignment)
    await db.flush()
    
    # M21: Audit self-assignment
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=member_id,
            category=HistoryCategory.ACTIVITY,
            activity_type=ActivityType.ACTIVITY_ASSIGNED,
            title="Activity Self-Assigned",
            description=f"Member chose activity '{activity.title}'",
            extra_data={
                "activity_id": str(activity_id),
                "activity_title": activity.title,
                "assignment_id": str(assignment.id),
                "self_assigned": True
            },
            actor_id=member_id,
            retention_days=365
        )
    except Exception:
        pass
    
    await db.commit()
    await db.refresh(assignment)
    
    return assignment







