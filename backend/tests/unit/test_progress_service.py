"""Comprehensive unit tests for progress_service.py - Tests all service functions."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException

from app.services import progress_service
from app.schemas.progress import ProgressCreate
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence
from app.models.activity import Activity, ActivityStatus


# ============================================================================
# ADD_PROGRESS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_add_progress_success():
    """Test: Progress update created successfully when member owns assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    # Create mock assignment
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    
    # Create mock database session
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    # Create progress data
    data = ProgressCreate(
        title="First Update",
        description="Started working on the task"
    )
    
    # Mock datetime
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        mock_datetime.now.return_value = mock_now
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        result = await progress_service.add_progress(
            assignment_id=assignment_id,
            data=data,
            member_id=member_id,
            db=mock_db
        )
    
    assert result.assignment_id == assignment_id
    assert result.title == "First Update"
    assert result.description == "Started working on the task"
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_add_progress_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    data = ProgressCreate(title="Update", description="Test")
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.add_progress(
            assignment_id=assignment_id,
            data=data,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_add_progress_unauthorized_different_member():
    """Test: 403 when member doesn't own the assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    other_member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = other_member_id
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    data = ProgressCreate(title="Update", description="Test")
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.add_progress(
            assignment_id=assignment_id,
            data=data,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "NOT_AUTHORIZED"


@pytest.mark.asyncio
async def test_add_progress_with_long_title():
    """Test: Progress update with maximum length title."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    long_title = "A" * 255
    data = ProgressCreate(title=long_title, description="Long title test")
    
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = datetime.now(timezone.utc)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        result = await progress_service.add_progress(
            assignment_id=assignment_id,
            data=data,
            member_id=member_id,
            db=mock_db
        )
    
    assert result.title == long_title


# ============================================================================
# GET_PROGRESS_TIMELINE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_progress_timeline_success_as_member():
    """Test: Member retrieves their own progress timeline."""
    assignment_id = uuid4()
    user_id = uuid4()
    
    # Create mock progress and evidence
    mock_evidence = MagicMock(spec=Evidence)
    mock_evidence.id = uuid4()
    mock_evidence.file_path = "/photos/evidence1.jpg"
    
    mock_progress = MagicMock(spec=ProgressUpdate)
    mock_progress.id = uuid4()
    mock_progress.assignment_id = assignment_id
    mock_progress.title = "Progress Update 1"
    mock_progress.evidence_items = [mock_evidence]
    mock_progress.created_at = datetime.now(timezone.utc)
    
    # Create mock activity
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = uuid4()
    mock_activity.created_by = uuid4()
    
    # Create mock assignment
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = user_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    
    # First call to get assignment
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_assignment
    
    # Second call to get progress updates
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = [mock_progress]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result = await progress_service.get_progress_timeline(
        assignment_id=assignment_id,
        user_id=user_id,
        db=mock_db
    )
    
    assert len(result) == 1
    assert result[0].title == "Progress Update 1"
    assert mock_db.execute.call_count == 2


@pytest.mark.asyncio
async def test_get_progress_timeline_success_as_admin():
    """Test: Admin retrieves progress timeline, whoever created the activity."""
    assignment_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_progress = MagicMock(spec=ProgressUpdate)
    mock_progress.evidence_items = []
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_assignment
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = [mock_progress]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result = await progress_service.get_progress_timeline(
        assignment_id=assignment_id,
        user_id=admin_id,
        db=mock_db,
        user_role="admin"
    )
    
    assert len(result) == 1


@pytest.mark.asyncio
async def test_get_progress_timeline_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    user_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.get_progress_timeline(
            assignment_id=assignment_id,
            user_id=user_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_get_progress_timeline_unauthorized_member():
    """Test: 403 when member tries to view someone else's progress."""
    assignment_id = uuid4()
    user_id = uuid4()
    other_member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = other_member_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.get_progress_timeline(
            assignment_id=assignment_id,
            user_id=user_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "NOT_AUTHORIZED"


@pytest.mark.asyncio
async def test_get_progress_timeline_empty_progress():
    """Test: Returns empty list when no progress updates exist."""
    assignment_id = uuid4()
    user_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = user_id
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = user_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_assignment
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result = await progress_service.get_progress_timeline(
        assignment_id=assignment_id,
        user_id=user_id,
        db=mock_db
    )
    
    assert result == []


# ============================================================================
# SUBMIT_FOR_REVIEW Tests
# ============================================================================

@pytest.mark.asyncio
async def test_submit_for_review_success():
    """Test: Assignment successfully submitted for review with progress and evidence."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    # Create mock evidence and progress
    mock_evidence = MagicMock(spec=Evidence)
    mock_progress = MagicMock(spec=ProgressUpdate)
    mock_progress.evidence_items = [mock_evidence]
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    mock_assignment.progress_updates = [mock_progress]
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        mock_datetime.now.return_value = mock_now
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        result = await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert result.status == AssignmentStatus.UNDER_REVIEW
    assert result.submitted_at == mock_now
    mock_db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_submit_for_review_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_submit_for_review_unauthorized():
    """Test: 403 when member doesn't own the assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    other_member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = other_member_id
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "NOT_AUTHORIZED"


@pytest.mark.asyncio
async def test_submit_for_review_invalid_status():
    """Test: 409 when assignment is not IN_PROGRESS."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATUS"


@pytest.mark.asyncio
async def test_submit_for_review_no_progress_updates():
    """Test: 409 when no progress updates exist."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    mock_assignment.progress_updates = []
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "NO_PROGRESS_UPDATES"


@pytest.mark.asyncio
async def test_submit_for_review_no_evidence():
    """Test: 409 when progress updates exist but no evidence."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_progress = MagicMock(spec=ProgressUpdate)
    mock_progress.evidence_items = []
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    mock_assignment.progress_updates = [mock_progress]
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "NO_EVIDENCE"


@pytest.mark.asyncio
async def test_submit_for_review_multiple_progress_updates():
    """Test: Successful submission with multiple progress updates with evidence."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    # Create multiple progress updates with evidence
    mock_evidence1 = MagicMock(spec=Evidence)
    mock_evidence2 = MagicMock(spec=Evidence)
    
    mock_progress1 = MagicMock(spec=ProgressUpdate)
    mock_progress1.evidence_items = [mock_evidence1]
    
    mock_progress2 = MagicMock(spec=ProgressUpdate)
    mock_progress2.evidence_items = [mock_evidence2]
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    mock_assignment.progress_updates = [mock_progress1, mock_progress2]
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = datetime.now(timezone.utc)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        result = await progress_service.submit_for_review(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert result.status == AssignmentStatus.UNDER_REVIEW


# ============================================================================
# START_ASSIGNMENT Tests
# ============================================================================

@pytest.mark.asyncio
async def test_start_assignment_success():
    """Test: Assignment successfully started transitions from ASSIGNED to IN_PROGRESS."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        mock_datetime.now.return_value = mock_now
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        result = await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert result.status == AssignmentStatus.IN_PROGRESS
    assert result.started_at == mock_now
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_start_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ASSIGNMENT_NOT_FOUND"


@pytest.mark.asyncio
async def test_start_assignment_unauthorized():
    """Test: 403 when member doesn't own the assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    other_member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = other_member_id
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "NOT_AUTHORIZED"


@pytest.mark.asyncio
async def test_start_assignment_invalid_status_in_progress():
    """Test: 409 when assignment is already IN_PROGRESS."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "INVALID_STATUS"


@pytest.mark.asyncio
async def test_start_assignment_invalid_status_under_review():
    """Test: 409 when assignment is UNDER_REVIEW."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.UNDER_REVIEW
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_start_assignment_invalid_status_verified():
    """Test: 409 when assignment is VERIFIED."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.VERIFIED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_start_assignment_timestamps_updated():
    """Test: Timestamps are correctly set when starting assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = member_id
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.progress_service.datetime') as mock_datetime:
        mock_now = datetime(2024, 6, 15, 14, 30, 0, tzinfo=timezone.utc)
        mock_datetime.now.return_value = mock_now
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)
        
        await progress_service.start_assignment(
            assignment_id=assignment_id,
            member_id=member_id,
            db=mock_db
        )
    
    # Verify started_at was set
    assert mock_assignment.started_at == mock_now
    assert mock_assignment.updated_at == mock_now
