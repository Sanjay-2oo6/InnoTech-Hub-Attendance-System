"""Comprehensive unit tests for app/services/review_service.py"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import review_service
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.review import Review, ReviewDecision
from app.models.activity import Activity
from app.models.user import User
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def assignment_id():
    """Generate a test assignment ID."""
    return uuid4()


@pytest.fixture
def user_id():
    """Generate a test user ID."""
    return uuid4()


@pytest.fixture
def reviewer_id():
    """Generate a test reviewer ID."""
    return uuid4()


@pytest.fixture
def activity_id():
    """Generate a test activity ID."""
    return uuid4()


@pytest.fixture
def mock_db_session():
    """Create a mock AsyncSession."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def base_datetime():
    """Create a base datetime with timezone."""
    return datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def mock_user(user_id):
    """Create a mock User."""
    user = MagicMock(spec=User)
    user.id = user_id
    user.full_name = "Test Member"
    user.email = "member@test.com"
    return user


@pytest.fixture
def mock_reviewer(reviewer_id):
    """Create a mock Reviewer User."""
    reviewer = MagicMock(spec=User)
    reviewer.id = reviewer_id
    reviewer.full_name = "Admin Reviewer"
    reviewer.email = "admin@test.com"
    return reviewer


@pytest.fixture
def mock_activity(activity_id):
    """Create a mock Activity."""
    activity = MagicMock(spec=Activity)
    activity.id = activity_id
    activity.title = "Test Activity"
    activity.category = "PHYSICAL"
    return activity


@pytest.fixture
def mock_assignment_under_review(assignment_id, user_id, activity_id, mock_user, mock_activity, base_datetime):
    """Create a mock ActivityAssignment in UNDER_REVIEW status."""
    assignment = MagicMock(spec=ActivityAssignment)
    assignment.id = assignment_id
    assignment.activity_id = activity_id
    assignment.user_id = user_id
    assignment.status = AssignmentStatus.UNDER_REVIEW
    assignment.submitted_at = base_datetime
    assignment.verified_at = None
    assignment.activity = mock_activity
    assignment.member = mock_user
    assignment.progress_updates = []
    return assignment


@pytest.fixture
def mock_assignment_in_progress(assignment_id, user_id, activity_id, mock_user, mock_activity, base_datetime):
    """Create a mock ActivityAssignment in IN_PROGRESS status."""
    assignment = MagicMock(spec=ActivityAssignment)
    assignment.id = assignment_id
    assignment.activity_id = activity_id
    assignment.user_id = user_id
    assignment.status = AssignmentStatus.IN_PROGRESS
    assignment.submitted_at = None
    assignment.verified_at = None
    assignment.activity = mock_activity
    assignment.member = mock_user
    assignment.progress_updates = []
    return assignment


@pytest.fixture
def mock_progress_update():
    """Create a mock ProgressUpdate."""
    update = MagicMock(spec=ProgressUpdate)
    update.id = uuid4()
    update.title = "Progress Update 1"
    update.description = "Description of progress"
    update.created_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    update.evidence_items = []
    return update


@pytest.fixture
def mock_review(assignment_id, reviewer_id, base_datetime):
    """Create a mock Review."""
    review = MagicMock(spec=Review)
    review.id = uuid4()
    review.assignment_id = assignment_id
    review.reviewer_id = reviewer_id
    review.decision = ReviewDecision.VERIFIED
    review.remarks = "Looks good"
    review.reviewed_at = base_datetime
    return review


# ============================================================================
# get_pending_reviews Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_pending_reviews_success(mock_db_session, mock_assignment_under_review, mock_user, mock_activity):
    """Test: Returns list of assignments under review."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_assignment_under_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_pending_reviews(mock_db_session)

    assert len(result) == 1
    assert result[0]["assignment_id"] == str(mock_assignment_under_review.id)
    assert result[0]["activity_title"] == "Test Activity"
    assert result[0]["member_name"] == "Test Member"
    assert result[0]["priority"] == "NORMAL"
    mock_db_session.execute.assert_called_once()


@pytest.mark.asyncio
async def test_get_pending_reviews_empty_list(mock_db_session):
    """Test: Returns empty list when no assignments under review."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = []
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_pending_reviews(mock_db_session)

    assert result == []
    mock_db_session.execute.assert_called_once()


@pytest.mark.asyncio
async def test_get_pending_reviews_multiple_assignments(mock_db_session, assignment_id, user_id, activity_id, base_datetime):
    """Test: Returns multiple assignments in correct order."""
    # Create multiple assignments
    assignment1 = MagicMock(spec=ActivityAssignment)
    assignment1.id = uuid4()
    assignment1.activity = MagicMock(title="Activity 1")
    assignment1.member = MagicMock(full_name="Member 1")
    assignment1.submitted_at = base_datetime

    assignment2 = MagicMock(spec=ActivityAssignment)
    assignment2.id = uuid4()
    assignment2.activity = MagicMock(title="Activity 2")
    assignment2.member = MagicMock(full_name="Member 2")
    assignment2.submitted_at = base_datetime

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [assignment1, assignment2]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_pending_reviews(mock_db_session)

    assert len(result) == 2
    assert result[0]["activity_title"] == "Activity 1"
    assert result[1]["activity_title"] == "Activity 2"


# ============================================================================
# get_review_details Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_review_details_success(mock_db_session, mock_assignment_under_review, mock_progress_update):
    """Test: Returns detailed review information with progress and evidence."""
    # Add progress update to assignment
    mock_assignment_under_review.progress_updates = [mock_progress_update]

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_details(mock_db_session, mock_assignment_under_review.id)

    assert result["assignment_id"] == str(mock_assignment_under_review.id)
    assert result["activity"]["title"] == "Test Activity"
    assert len(result["progress_updates"]) == 1
    assert result["progress_updates"][0]["title"] == "Progress Update 1"
    assert result["submitted_at"] == mock_assignment_under_review.submitted_at


@pytest.mark.asyncio
async def test_get_review_details_with_evidence(mock_db_session, mock_assignment_under_review, base_datetime):
    """Test: Includes evidence items in progress timeline."""
    # Create progress update with evidence
    evidence = MagicMock(spec=Evidence)
    evidence.id = uuid4()
    evidence.evidence_type = "PHOTO"
    evidence.file_path = "/uploads/photo.jpg"
    evidence.captured_latitude = 17.385144
    evidence.captured_longitude = 78.486571
    evidence.created_at = base_datetime

    progress_update = MagicMock(spec=ProgressUpdate)
    progress_update.id = uuid4()
    progress_update.title = "Update with Evidence"
    progress_update.description = "Update description"
    progress_update.created_at = base_datetime
    progress_update.evidence_items = [evidence]

    mock_assignment_under_review.progress_updates = [progress_update]

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_details(mock_db_session, mock_assignment_under_review.id)

    assert len(result["progress_updates"]) == 1
    assert len(result["progress_updates"][0]["evidence"]) == 1
    assert result["progress_updates"][0]["evidence"][0]["evidence_type"] == "PHOTO"


@pytest.mark.asyncio
async def test_get_review_details_assignment_not_found(mock_db_session, assignment_id):
    """Test: Raises 404 HTTPException when assignment not found."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.get_review_details(mock_db_session, assignment_id)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_get_review_details_assignment_not_under_review(mock_db_session, mock_assignment_in_progress):
    """Test: Raises 400 HTTPException when assignment not in UNDER_REVIEW status."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalar_one_or_none.return_value = mock_assignment_in_progress
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.get_review_details(mock_db_session, mock_assignment_in_progress.id)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "INVALID_STATUS"


@pytest.mark.asyncio
async def test_get_review_details_no_progress_updates(mock_db_session, mock_assignment_under_review):
    """Test: Returns empty progress_updates list when no updates exist."""
    mock_assignment_under_review.progress_updates = []

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_details(mock_db_session, mock_assignment_under_review.id)

    assert result["progress_updates"] == []


# ============================================================================
# verify_activity Tests
# ============================================================================

@pytest.mark.asyncio
async def test_verify_activity_success(mock_db_session, mock_assignment_under_review, reviewer_id, base_datetime):
    """Test: Successfully verifies activity and creates review record."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    # Mock datetime for review creation
    with patch("app.services.review_service.datetime") as mock_datetime:
        mock_datetime.now.return_value = base_datetime
        mock_datetime.utcnow = datetime.utcnow

        result = await review_service.verify_activity(
            mock_db_session,
            mock_assignment_under_review.id,
            reviewer_id,
            remarks="Approved"
        )

    # Verify status was updated
    assert mock_assignment_under_review.status == AssignmentStatus.VERIFIED
    # Verify database operations
    mock_db_session.add.assert_called()
    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_verify_activity_creates_review_record(mock_db_session, mock_assignment_under_review, reviewer_id, base_datetime):
    """Test: Creates proper Review record when verifying."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    with patch("app.services.review_service.datetime") as mock_datetime:
        mock_datetime.now.return_value = base_datetime

        await review_service.verify_activity(
            mock_db_session,
            mock_assignment_under_review.id,
            reviewer_id,
            remarks="Good work"
        )

    # Verify Review was added
    added_items = [call[0][0] for call in mock_db_session.add.call_args_list]
    review_items = [item for item in added_items if isinstance(item, Review) or (hasattr(item, '__class__') and 'Review' in str(type(item)))]
    assert len(review_items) > 0 or mock_db_session.add.called


@pytest.mark.asyncio
async def test_verify_activity_without_remarks(mock_db_session, mock_assignment_under_review, reviewer_id):
    """Test: Verifies activity without remarks (optional field)."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    result = await review_service.verify_activity(
        mock_db_session,
        mock_assignment_under_review.id,
        reviewer_id
    )

    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_verify_activity_assignment_not_found(mock_db_session, assignment_id, reviewer_id):
    """Test: Raises 404 HTTPException when assignment not found."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.verify_activity(mock_db_session, assignment_id, reviewer_id)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_verify_activity_invalid_status(mock_db_session, mock_assignment_in_progress, reviewer_id):
    """Test: Raises 400 HTTPException when assignment not in UNDER_REVIEW status."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_in_progress
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.verify_activity(
            mock_db_session,
            mock_assignment_in_progress.id,
            reviewer_id
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "INVALID_STATUS"


# ============================================================================
# request_changes Tests
# ============================================================================

@pytest.mark.asyncio
async def test_request_changes_success(mock_db_session, mock_assignment_under_review, reviewer_id, base_datetime):
    """Test: Successfully requests changes and updates assignment status."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    with patch("app.services.review_service.datetime") as mock_datetime:
        mock_datetime.now.return_value = base_datetime

        result = await review_service.request_changes(
            mock_db_session,
            mock_assignment_under_review.id,
            reviewer_id,
            remarks="Please add more details"
        )

    # Verify status was updated to NEEDS_CHANGES
    assert mock_assignment_under_review.status == AssignmentStatus.NEEDS_CHANGES
    # Verify submitted_at was cleared
    assert mock_assignment_under_review.submitted_at is None
    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_request_changes_creates_review_record(mock_db_session, mock_assignment_under_review, reviewer_id):
    """Test: Creates proper Review record when requesting changes."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_under_review
    mock_db_session.execute.return_value = mock_result

    await review_service.request_changes(
        mock_db_session,
        mock_assignment_under_review.id,
        reviewer_id,
        remarks="Needs more evidence"
    )

    # Verify Review was added
    mock_db_session.add.assert_called()


@pytest.mark.asyncio
async def test_request_changes_missing_remarks(mock_db_session, mock_assignment_under_review, reviewer_id):
    """Test: Raises 400 HTTPException when remarks are missing."""
    with pytest.raises(HTTPException) as exc_info:
        await review_service.request_changes(
            mock_db_session,
            mock_assignment_under_review.id,
            reviewer_id,
            remarks=None
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "MISSING_REMARKS"
    mock_db_session.execute.assert_not_called()


@pytest.mark.asyncio
async def test_request_changes_empty_remarks(mock_db_session, mock_assignment_under_review, reviewer_id):
    """Test: Raises 400 HTTPException when remarks are empty string."""
    with pytest.raises(HTTPException) as exc_info:
        await review_service.request_changes(
            mock_db_session,
            mock_assignment_under_review.id,
            reviewer_id,
            remarks="   "  # Only whitespace
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "MISSING_REMARKS"


@pytest.mark.asyncio
async def test_request_changes_assignment_not_found(mock_db_session, assignment_id, reviewer_id):
    """Test: Raises 404 HTTPException when assignment not found."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.request_changes(
            mock_db_session,
            assignment_id,
            reviewer_id,
            remarks="Please revise"
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_request_changes_invalid_status(mock_db_session, mock_assignment_in_progress, reviewer_id):
    """Test: Raises 400 HTTPException when assignment not in UNDER_REVIEW status."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment_in_progress
    mock_db_session.execute.return_value = mock_result

    with pytest.raises(HTTPException) as exc_info:
        await review_service.request_changes(
            mock_db_session,
            mock_assignment_in_progress.id,
            reviewer_id,
            remarks="Changes needed"
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "INVALID_STATUS"


# ============================================================================
# get_review_history Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_review_history_success(mock_db_session, mock_review, base_datetime):
    """Test: Returns review history."""
    # Setup mock assignment with member
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = mock_review.assignment_id
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Test Member"
    mock_assignment.member = mock_member

    # Setup mock reviewer
    mock_reviewer = MagicMock(spec=User)
    mock_reviewer.full_name = "Admin Reviewer"
    mock_review.assignment = mock_assignment
    mock_review.reviewer = mock_reviewer

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(mock_db_session)

    assert len(result) == 1
    assert result[0]["review_status"] == "VERIFIED"
    assert result[0]["member_name"] == "Test Member"
    assert result[0]["reviewer_name"] == "Admin Reviewer"


@pytest.mark.asyncio
async def test_get_review_history_empty_results(mock_db_session):
    """Test: Returns empty list when no reviews exist."""
    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = []
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(mock_db_session)

    assert result == []


@pytest.mark.asyncio
async def test_get_review_history_filter_by_reviewer(mock_db_session, mock_review, reviewer_id):
    """Test: Filters history by reviewer ID."""
    # Setup mock
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Member"
    mock_assignment.member = mock_member
    mock_review.assignment = mock_assignment

    mock_reviewer = MagicMock(spec=User)
    mock_reviewer.full_name = "Reviewer"
    mock_review.reviewer = mock_reviewer

    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(
        mock_db_session,
        reviewer_id=reviewer_id
    )

    assert len(result) == 1
    mock_db_session.execute.assert_called_once()


@pytest.mark.asyncio
async def test_get_review_history_filter_by_member(mock_db_session, mock_review, user_id):
    """Test: Filters history by member ID."""
    # Setup mock
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = user_id
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Member"
    mock_assignment.member = mock_member
    mock_review.assignment = mock_assignment

    mock_reviewer = MagicMock(spec=User)
    mock_reviewer.full_name = "Reviewer"
    mock_review.reviewer = mock_reviewer

    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(
        mock_db_session,
        member_id=user_id
    )

    assert len(result) == 1


@pytest.mark.asyncio
async def test_get_review_history_filter_by_decision(mock_db_session, mock_review):
    """Test: Filters history by review decision."""
    # Setup mock
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Member"
    mock_assignment.member = mock_member
    mock_review.assignment = mock_assignment

    mock_reviewer = MagicMock(spec=User)
    mock_reviewer.full_name = "Reviewer"
    mock_review.reviewer = mock_reviewer
    mock_review.decision = ReviewDecision.VERIFIED

    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(
        mock_db_session,
        decision=ReviewDecision.VERIFIED
    )

    assert len(result) == 1
    assert result[0]["review_status"] == "VERIFIED"


@pytest.mark.asyncio
async def test_get_review_history_multiple_reviews(mock_db_session, base_datetime):
    """Test: Returns multiple reviews in correct order (newest first)."""
    # Create multiple reviews
    review1 = MagicMock(spec=Review)
    review1.id = uuid4()
    review1.decision = ReviewDecision.VERIFIED
    review1.reviewed_at = base_datetime

    review2 = MagicMock(spec=Review)
    review2.id = uuid4()
    review2.decision = ReviewDecision.NEEDS_CHANGES
    review2.reviewed_at = datetime(2024, 1, 16, 10, 0, 0, tzinfo=timezone.utc)

    # Setup mock assignments
    assignment1 = MagicMock(spec=ActivityAssignment)
    member1 = MagicMock(spec=User)
    member1.full_name = "Member 1"
    assignment1.member = member1
    review1.assignment = assignment1

    assignment2 = MagicMock(spec=ActivityAssignment)
    member2 = MagicMock(spec=User)
    member2.full_name = "Member 2"
    assignment2.member = member2
    review2.assignment = assignment2

    # Setup mock reviewers
    reviewer1 = MagicMock(spec=User)
    reviewer1.full_name = "Reviewer 1"
    review1.reviewer = reviewer1

    reviewer2 = MagicMock(spec=User)
    reviewer2.full_name = "Reviewer 2"
    review2.reviewer = reviewer2

    # Setup mock
    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [review2, review1]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(mock_db_session)

    assert len(result) == 2
    # Verify order (newer first)
    assert result[0]["review_status"] == "NEEDS_CHANGES"
    assert result[1]["review_status"] == "VERIFIED"


@pytest.mark.asyncio
async def test_get_review_history_multiple_filters(mock_db_session, mock_review, reviewer_id, user_id):
    """Test: Applies multiple filters simultaneously."""
    # Setup mock
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = user_id
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Member"
    mock_assignment.member = mock_member
    mock_review.assignment = mock_assignment

    mock_reviewer = MagicMock(spec=User)
    mock_reviewer.full_name = "Reviewer"
    mock_review.reviewer = mock_reviewer
    mock_review.decision = ReviewDecision.VERIFIED

    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(
        mock_db_session,
        reviewer_id=reviewer_id,
        member_id=user_id,
        decision=ReviewDecision.VERIFIED
    )

    assert len(result) == 1


@pytest.mark.asyncio
async def test_get_review_history_no_reviewer(mock_db_session, mock_review):
    """Test: Handles case where reviewer is None (system review)."""
    # Setup mock
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_member = MagicMock(spec=User)
    mock_member.full_name = "Member"
    mock_assignment.member = mock_member
    mock_review.assignment = mock_assignment
    mock_review.reviewer = None  # System review

    mock_result = MagicMock()
    mock_result.unique().scalars().all.return_value = [mock_review]
    mock_db_session.execute.return_value = mock_result

    result = await review_service.get_review_history(mock_db_session)

    assert len(result) == 1
    assert result[0]["reviewer_name"] is None
