"""Comprehensive unit tests for activity_service.py - Tests all service functions."""

import pytest
from uuid import uuid4
from fastapi import HTTPException
from app.services import activity_service
from app.schemas.activity import ActivityCreate, ActivityUpdate
from app.models.activity import ActivityStatus, ActivityPriority
from app.models.activity_assignment import AssignmentStatus


# ============================================================================
# CREATE_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_create_activity_success(test_db, test_admin_user):
    """Test: Activity created with DRAFT status and all fields set."""
    data = ActivityCreate(
        session_id=None,
        title="Test Activity",
        description="Test description",
        category="Testing",
        priority="HIGH"
    )
    
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    assert activity.id is not None
    assert activity.title == "Test Activity"
    assert activity.description == "Test description"
    assert activity.category == "Testing"
    assert activity.priority == ActivityPriority.HIGH
    assert activity.status == ActivityStatus.DRAFT
    assert activity.created_by == test_admin_user.id
    assert activity.created_at is not None
    assert activity.updated_at is not None


@pytest.mark.asyncio
async def test_create_activity_with_session(test_db, test_admin_user, test_session):
    """Test: Activity created with session_id properly linked."""
    data = ActivityCreate(
        session_id=test_session.id,
        title="Session Activity",
        description="Linked to session",
        category="Event",
        priority="MEDIUM"
    )
    
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    assert activity.session_id == test_session.id
    assert activity.status == ActivityStatus.DRAFT


@pytest.mark.asyncio
async def test_create_activity_session_not_found(test_db, test_admin_user):
    """Test: 404 when session doesn't exist."""
    fake_session_id = uuid4()
    data = ActivityCreate(
        session_id=fake_session_id,
        title="Bad Activity",
        description="Invalid session",
        category="Testing",
        priority="LOW"
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "SESSION_NOT_FOUND"


# ============================================================================
# GET_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_activity_success(test_db, test_admin_user):
    """Test: Activity retrieved by ID with assignment_count populated."""
    data = ActivityCreate(
        session_id=None,
        title="Get Test Activity",
        description="Testing retrieval",
        category="Testing",
        priority="LOW"
    )
    created = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    activity = await activity_service.get_activity(created.id, test_db)
    
    assert activity.id == created.id
    assert activity.title == "Get Test Activity"
    assert activity.assignment_count == 0


@pytest.mark.asyncio
async def test_get_activity_not_found(test_db):
    """Test: 404 for invalid activity ID."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.get_activity(fake_id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


# ============================================================================
# LIST_ACTIVITIES Tests
# ============================================================================

@pytest.mark.asyncio
async def test_list_activities_admin_success(test_db, test_admin_user):
    """Test: Admin sees only their own activities."""
    data1 = ActivityCreate(
        session_id=None,
        title="Admin Activity 1",
        description="First",
        category="Testing",
        priority="HIGH"
    )
    data2 = ActivityCreate(
        session_id=None,
        title="Admin Activity 2",
        description="Second",
        category="Testing",
        priority="LOW"
    )
    
    await activity_service.create_activity(data1, test_admin_user.id, test_db)
    await activity_service.create_activity(data2, test_admin_user.id, test_db)
    
    activities = await activity_service.list_activities(
        test_db,
        test_admin_user.id,
        "admin",
        session_id=None
    )
    
    assert len(activities) == 2
    assert all(a.created_by == test_admin_user.id for a in activities)


@pytest.mark.asyncio
async def test_list_activities_member_empty(test_db, test_member_user):
    """Test: Member with no assignments gets empty list."""
    activities = await activity_service.list_activities(
        test_db,
        test_member_user.id,
        "member",
        session_id=None
    )
    
    assert activities == []


@pytest.mark.asyncio
async def test_list_activities_member_with_assignments(test_db, test_admin_user, test_member_user):
    """Test: Member sees only their assigned activities."""
    from app.models.activity_assignment import ActivityAssignment
    
    # Create activity
    data = ActivityCreate(
        session_id=None,
        title="Assigned Activity",
        description="For member",
        category="Testing",
        priority="HIGH"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    # Assign to member
    assignment = ActivityAssignment(
        activity_id=activity.id,
        user_id=test_member_user.id,
        assigned_by=test_admin_user.id,
        status=AssignmentStatus.ASSIGNED
    )
    test_db.add(assignment)
    await test_db.commit()
    
    # List as member
    activities = await activity_service.list_activities(
        test_db,
        test_member_user.id,
        "member"
    )
    
    assert len(activities) == 1
    assert activities[0].id == activity.id


@pytest.mark.asyncio
async def test_list_activities_with_session_filter(test_db, test_admin_user, test_session):
    """Test: Session filter correctly limits results."""
    data_with_session = ActivityCreate(
        session_id=test_session.id,
        title="Session Activity",
        description="Has session",
        category="Event",
        priority="HIGH"
    )
    data_without_session = ActivityCreate(
        session_id=None,
        title="Independent Activity",
        description="No session",
        category="General",
        priority="LOW"
    )
    
    await activity_service.create_activity(data_with_session, test_admin_user.id, test_db)
    await activity_service.create_activity(data_without_session, test_admin_user.id, test_db)
    
    activities = await activity_service.list_activities(
        test_db,
        test_admin_user.id,
        "admin",
        session_id=test_session.id
    )
    
    assert len(activities) == 1
    assert activities[0].session_id == test_session.id


# ============================================================================
# UPDATE_ACTIVITY Tests (already mostly complete, additions)
# ============================================================================

@pytest.mark.asyncio
async def test_update_activity_success(test_db, test_admin_user):
    """Test: Fields updated, status unchanged."""
    data = ActivityCreate(
        session_id=None,
        title="Original Title",
        description="Original description",
        category="Original",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    original_status = activity.status
    
    update_data = ActivityUpdate(
        title="Updated Title",
        priority="CRITICAL"
    )
    updated = await activity_service.update_activity(
        activity.id,
        update_data,
        test_admin_user.id,
        test_db
    )
    
    assert updated.title == "Updated Title"
    assert updated.priority == ActivityPriority.CRITICAL
    assert updated.description == "Original description"
    assert updated.category == "Original"
    assert updated.status == original_status
    assert updated.created_by == test_admin_user.id


@pytest.mark.asyncio
async def test_update_activity_not_found(test_db, test_admin_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    update_data = ActivityUpdate(title="New Title")
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.update_activity(
            fake_id,
            update_data,
            test_admin_user.id,
            test_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_update_activity_by_another_admin(test_db, test_admin_user):
    """Test: admins share activities, so one can edit another's draft."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    updated = await activity_service.update_activity(
        activity.id, ActivityUpdate(title="Corrected Title"), uuid4(), test_db
    )
    
    assert updated.title == "Corrected Title"
    assert updated.created_by == test_admin_user.id


@pytest.mark.asyncio
async def test_update_activity_published_error(test_db, test_admin_user):
    """Test: 409 once published, because members may already be working to it."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.update_activity(
            activity.id, ActivityUpdate(title="Too late"), test_admin_user.id, test_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_PUBLISHED"


@pytest.mark.asyncio
async def test_update_activity_cancelled_error(test_db, test_admin_user):
    """Test: 409 when trying to update cancelled activity."""
    data = ActivityCreate(
        session_id=None,
        title="To Be Cancelled",
        description="Will cancel",
        category="Testing",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    activity.status = ActivityStatus.CANCELLED
    await test_db.commit()
    await test_db.refresh(activity)
    
    update_data = ActivityUpdate(title="Should Fail")
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.update_activity(
            activity.id,
            update_data,
            test_admin_user.id,
            test_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_CANCELLED"


@pytest.mark.asyncio
async def test_update_activity_archived_error(test_db, test_admin_user):
    """Test: 409 when trying to update archived activity."""
    data = ActivityCreate(
        session_id=None,
        title="To Be Archived",
        description="Will archive",
        category="Testing",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    activity.status = ActivityStatus.ARCHIVED
    await test_db.commit()
    await test_db.refresh(activity)
    
    update_data = ActivityUpdate(title="Should Fail")
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.update_activity(
            activity.id,
            update_data,
            test_admin_user.id,
            test_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_ARCHIVED"


# ============================================================================
# PUBLISH_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_publish_activity_success(test_db, test_admin_user):
    """Test: DRAFT activity published successfully."""
    data = ActivityCreate(
        session_id=None,
        title="To Publish",
        description="Publishing this",
        category="Testing",
        priority="HIGH"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    published = await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    assert published.status == ActivityStatus.PUBLISHED
    assert published.id == activity.id


@pytest.mark.asyncio
async def test_publish_activity_not_found(test_db, test_admin_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.publish_activity(fake_id, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_publish_activity_by_another_admin(test_db, test_admin_user):
    """Test: admins share activities, so one can publish another's."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    published = await activity_service.publish_activity(activity.id, uuid4(), test_db)
    
    assert published.status == ActivityStatus.PUBLISHED


@pytest.mark.asyncio
async def test_publish_activity_invalid_state(test_db, test_admin_user):
    """Test: 409 when trying to publish non-DRAFT activity."""
    data = ActivityCreate(
        session_id=None,
        title="Already Published",
        description="Can't publish twice",
        category="Testing",
        priority="MEDIUM"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    activity.status = ActivityStatus.PUBLISHED
    await test_db.commit()
    await test_db.refresh(activity)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATE_TRANSITION"


# ============================================================================
# CANCEL_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_cancel_activity_success(test_db, test_admin_user):
    """Test: Activity cancelled with reason recorded."""
    data = ActivityCreate(
        session_id=None,
        title="To Cancel",
        description="Will cancel",
        category="Testing",
        priority="HIGH"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    cancelled = await activity_service.cancel_activity(
        activity.id,
        test_admin_user.id,
        "Resource unavailable",
        test_db
    )
    
    assert cancelled.status == ActivityStatus.CANCELLED
    assert cancelled.cancelled_by == test_admin_user.id
    assert cancelled.cancelled_reason == "Resource unavailable"
    assert cancelled.cancelled_at is not None


@pytest.mark.asyncio
async def test_cancel_activity_not_found(test_db, test_admin_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.cancel_activity(
            fake_id,
            test_admin_user.id,
            "Reason",
            test_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_cancel_activity_by_another_admin(test_db, test_admin_user):
    """Test: admins share activities, and the one who cancelled is recorded."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    other_admin_id = uuid4()
    cancelled = await activity_service.cancel_activity(activity.id, other_admin_id, "Reason", test_db)
    
    assert cancelled.status == ActivityStatus.CANCELLED
    assert cancelled.cancelled_by == other_admin_id


@pytest.mark.asyncio
async def test_cancel_activity_already_cancelled(test_db, test_admin_user):
    """Test: 409 when trying to cancel already cancelled activity."""
    data = ActivityCreate(
        session_id=None,
        title="Double Cancel",
        description="Cancel twice",
        category="Testing",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    await activity_service.cancel_activity(
        activity.id,
        test_admin_user.id,
        "First cancellation",
        test_db
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.cancel_activity(
            activity.id,
            test_admin_user.id,
            "Second cancellation",
            test_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.asyncio
async def test_cancel_activity_archived_error(test_db, test_admin_user):
    """Test: 409 when trying to cancel archived activity."""
    data = ActivityCreate(
        session_id=None,
        title="Already Archived",
        description="Can't cancel",
        category="Testing",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    activity.status = ActivityStatus.ARCHIVED
    await test_db.commit()
    await test_db.refresh(activity)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.cancel_activity(
            activity.id,
            test_admin_user.id,
            "Reason",
            test_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATE_TRANSITION"


# ============================================================================
# ARCHIVE_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_archive_activity_success(test_db, test_admin_user):
    """Test: Activity archived successfully."""
    data = ActivityCreate(
        session_id=None,
        title="To Archive",
        description="Will archive",
        category="Testing",
        priority="HIGH"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    archived = await activity_service.archive_activity(activity.id, test_admin_user.id, test_db)
    
    assert archived.status == ActivityStatus.ARCHIVED
    assert archived.archived_at is not None


@pytest.mark.asyncio
async def test_archive_activity_not_found(test_db, test_admin_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.archive_activity(fake_id, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_archive_activity_by_another_admin(test_db, test_admin_user):
    """Test: admins share activities, so one can archive another's."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    archived = await activity_service.archive_activity(activity.id, uuid4(), test_db)
    
    assert archived.status == ActivityStatus.ARCHIVED


@pytest.mark.asyncio
async def test_archive_cancelled_activity(test_db, test_admin_user):
    """Test: a cancelled activity can be archived, and stays marked as cancelled by whom."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Cancelled", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    await activity_service.cancel_activity(activity.id, test_admin_user.id, "Reason", test_db)
    
    archived = await activity_service.archive_activity(activity.id, test_admin_user.id, test_db)
    
    assert archived.status == ActivityStatus.ARCHIVED
    assert archived.cancelled_by == test_admin_user.id


@pytest.mark.asyncio
async def test_archive_activity_already_archived(test_db, test_admin_user):
    """Test: 409 when trying to archive already archived activity."""
    data = ActivityCreate(
        session_id=None,
        title="Already Archived",
        description="Can't archive twice",
        category="Testing",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    await activity_service.archive_activity(activity.id, test_admin_user.id, test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.archive_activity(activity.id, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATE_TRANSITION"


# ============================================================================
# DUPLICATE_ACTIVITY Tests
# ============================================================================

@pytest.mark.asyncio
async def test_duplicate_activity_success(test_db, test_admin_user):
    """Test: Activity duplicated with new ID, title marked as copy."""
    data = ActivityCreate(
        session_id=None,
        title="Original Activity",
        description="Original description",
        category="Testing",
        priority="HIGH"
    )
    original = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    duplicate = await activity_service.duplicate_activity(original.id, test_admin_user.id, test_db)
    
    assert duplicate.id != original.id
    assert duplicate.title == "Original Activity (Copy)"
    assert duplicate.description == original.description
    assert duplicate.category == original.category
    assert duplicate.priority == original.priority
    assert duplicate.status == ActivityStatus.DRAFT
    assert duplicate.created_by == test_admin_user.id


@pytest.mark.asyncio
async def test_duplicate_activity_preserves_session(test_db, test_admin_user, test_session):
    """Test: Duplicate preserves session_id."""
    data = ActivityCreate(
        session_id=test_session.id,
        title="Session Activity",
        description="In session",
        category="Event",
        priority="MEDIUM"
    )
    original = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    duplicate = await activity_service.duplicate_activity(original.id, test_admin_user.id, test_db)
    
    assert duplicate.session_id == original.session_id


@pytest.mark.asyncio
async def test_duplicate_activity_not_found(test_db, test_admin_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.duplicate_activity(fake_id, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_duplicate_activity_by_another_admin(test_db, test_admin_user):
    """Test: the admin who duplicates an activity becomes the copy's creator."""
    activity = await activity_service.create_activity(
        ActivityCreate(title="Admin's Activity", category="Testing", priority="LOW"),
        test_admin_user.id,
        test_db
    )
    
    other_admin_id = uuid4()
    duplicate = await activity_service.duplicate_activity(activity.id, other_admin_id, test_db)
    
    assert duplicate.id != activity.id
    assert duplicate.created_by == other_admin_id


# ============================================================================
# CHOOSE_ACTIVITY Tests (Member self-assignment)
# ============================================================================

@pytest.mark.asyncio
async def test_choose_activity_success(test_db, test_admin_user, test_member_user, test_session):
    """Test: Member successfully self-assigns to published activity."""
    data = ActivityCreate(
        session_id=test_session.id,
        title="Available Activity",
        description="For members",
        category="Event",
        priority="HIGH"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    # Publish it first
    await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    # Member chooses it
    assignment = await activity_service.choose_activity(activity.id, test_member_user.id, test_db)
    
    assert assignment.activity_id == activity.id
    assert assignment.user_id == test_member_user.id
    assert assignment.assigned_by == test_member_user.id
    assert assignment.status == AssignmentStatus.ASSIGNED


@pytest.mark.asyncio
async def test_choose_activity_not_found(test_db, test_member_user):
    """Test: 404 for non-existent activity."""
    fake_id = uuid4()
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.choose_activity(fake_id, test_member_user.id, test_db)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_choose_activity_not_published(test_db, test_admin_user, test_member_user, test_session):
    """Test: 409 when activity is not PUBLISHED."""
    data = ActivityCreate(
        session_id=test_session.id,
        title="Draft Activity",
        description="Not published",
        category="Event",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.choose_activity(activity.id, test_member_user.id, test_db)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_PUBLISHED"


@pytest.mark.asyncio
async def test_choose_activity_no_session(test_db, test_admin_user, test_member_user):
    """Test: 409 when activity has no session."""
    data = ActivityCreate(
        session_id=None,
        title="No Session Activity",
        description="Not in session",
        category="General",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    # Publish it
    await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.choose_activity(activity.id, test_member_user.id, test_db)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_IN_SESSION"


@pytest.mark.asyncio
async def test_choose_activity_already_assigned(test_db, test_admin_user, test_member_user, test_session):
    """Test: 409 when member already assigned to activity."""
    from app.models.activity_assignment import ActivityAssignment
    
    data = ActivityCreate(
        session_id=test_session.id,
        title="Activity",
        description="Already assigned",
        category="Event",
        priority="LOW"
    )
    activity = await activity_service.create_activity(data, test_admin_user.id, test_db)
    
    await activity_service.publish_activity(activity.id, test_admin_user.id, test_db)
    
    # First assignment
    await activity_service.choose_activity(activity.id, test_member_user.id, test_db)
    
    # Try to assign again
    with pytest.raises(HTTPException) as exc_info:
        await activity_service.choose_activity(activity.id, test_member_user.id, test_db)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ALREADY_ASSIGNED"
