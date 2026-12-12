"""Comprehensive unit tests for activity_assignment_service.py - Tests all service functions."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch, call
from fastapi import HTTPException

from app.services import activity_assignment_service
from app.schemas.activity_assignment import AssignmentCreate
from app.models.activity import Activity, ActivityStatus
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.user import User


# ============================================================================
# ASSIGN_MEMBERS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_assign_members_success_single():
    """Test: Single member successfully assigned to published activity."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    # Mock activity
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = activity_id
    mock_activity.status = ActivityStatus.PUBLISHED
    mock_activity.title = "Setup Stage"
    
    # Mock member
    mock_member = MagicMock(spec=User)
    mock_member.id = member_id
    mock_member.role = "member"
    
    mock_db = AsyncMock()
    
    # First execute: get activity
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    # Second execute: validate members
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = [mock_member]
    
    # Third execute: check existing assignments
    mock_result3 = MagicMock()
    mock_result3.scalars.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]
    
    # Mock audit service by patching at import location
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock):
        data = AssignmentCreate(member_ids=[member_id])
        result = await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert len(result) == 1
    assert result[0].user_id == member_id
    assert result[0].activity_id == activity_id
    assert result[0].assigned_by == admin_id
    mock_db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_assign_members_success_multiple():
    """Test: Multiple members successfully assigned to published activity."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_ids = [uuid4(), uuid4(), uuid4()]
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = activity_id
    mock_activity.status = ActivityStatus.PUBLISHED
    mock_activity.title = "Multi-member Task"
    
    mock_members = [
        MagicMock(spec=User, id=mid, role="member") for mid in member_ids
    ]
    
    mock_db = AsyncMock()
    
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = mock_members
    
    mock_result3 = MagicMock()
    mock_result3.scalars.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]
    
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock):
        data = AssignmentCreate(member_ids=member_ids)
        result = await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert len(result) == 3
    user_ids = {assignment.user_id for assignment in result}
    assert user_ids == set(member_ids)


@pytest.mark.asyncio
async def test_assign_members_activity_not_found():
    """Test: 404 when activity doesn't exist."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_assign_members_activity_not_published():
    """Test: 409 when activity is not in PUBLISHED status."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.DRAFT
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_activity
    mock_db.execute.return_value = mock_result
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ACTIVITY_NOT_PUBLISHED"


@pytest.mark.asyncio
async def test_assign_members_activity_cancelled():
    """Test: 409 when activity is CANCELLED."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.CANCELLED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_activity
    mock_db.execute.return_value = mock_result
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_assign_members_invalid_member_not_found():
    """Test: 400 when member doesn't exist."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.PUBLISHED
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "INVALID_MEMBERS"


@pytest.mark.asyncio
async def test_assign_members_invalid_member_wrong_role():
    """Test: 400 when member has admin role instead of member role."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.PUBLISHED
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    # No users returned because the role filter excluded them
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_assign_members_duplicate_assignments():
    """Test: 409 when all members already have assignments."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.PUBLISHED
    
    mock_member = MagicMock(spec=User)
    mock_member.id = member_id
    mock_member.role = "member"
    
    # Existing assignment
    mock_existing = MagicMock(spec=ActivityAssignment)
    mock_existing.user_id = member_id
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = [mock_member]
    
    mock_result3 = MagicMock()
    mock_result3.scalars.return_value.all.return_value = [mock_existing]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]
    
    data = AssignmentCreate(member_ids=[member_id])
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "DUPLICATE_ASSIGNMENTS"


@pytest.mark.asyncio
async def test_assign_members_partial_duplicates():
    """Test: Only new members assigned when some already have assignments."""
    activity_id = uuid4()
    admin_id = uuid4()
    member1_id = uuid4()
    member2_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.PUBLISHED
    mock_activity.title = "Partial Assign"
    
    mock_member1 = MagicMock(spec=User, id=member1_id, role="member")
    mock_member2 = MagicMock(spec=User, id=member2_id, role="member")
    
    mock_existing = MagicMock(spec=ActivityAssignment)
    mock_existing.user_id = member1_id
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = [mock_member1, mock_member2]
    
    mock_result3 = MagicMock()
    mock_result3.scalars.return_value.all.return_value = [mock_existing]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]
    
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock):
        data = AssignmentCreate(member_ids=[member1_id, member2_id])
        result = await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    # Only member2 should be assigned
    assert len(result) == 1
    assert result[0].user_id == member2_id


@pytest.mark.asyncio
async def test_assign_members_audit_logging():
    """Test: Audit events are recorded for each member assignment."""
    activity_id = uuid4()
    admin_id = uuid4()
    member_ids = [uuid4(), uuid4()]
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.status = ActivityStatus.PUBLISHED
    mock_activity.title = "Audit Test Activity"
    
    mock_members = [
        MagicMock(spec=User, id=mid, role="member") for mid in member_ids
    ]
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.all.return_value = mock_members
    
    mock_result3 = MagicMock()
    mock_result3.scalars.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]
    
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        data = AssignmentCreate(member_ids=member_ids)
        await activity_assignment_service.assign_members(
            activity_id=activity_id,
            data=data,
            admin_id=admin_id,
            db=mock_db
        )
    
    # Verify audit was called for each member
    assert mock_audit.call_count == 2


# ============================================================================
# GET_ACTIVITY_ASSIGNMENTS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_activity_assignments_success():
    """Test: Admin retrieves all assignments for their activity."""
    activity_id = uuid4()
    admin_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = activity_id
    mock_activity.created_by = admin_id
    
    mock_member = MagicMock(spec=User)
    mock_member.id = uuid4()
    
    mock_assignment1 = MagicMock(spec=ActivityAssignment)
    mock_assignment1.member = mock_member
    
    mock_assignment2 = MagicMock(spec=ActivityAssignment)
    mock_assignment2.member = mock_member
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = [
        mock_assignment1, mock_assignment2
    ]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result = await activity_assignment_service.get_activity_assignments(
        activity_id=activity_id,
        admin_id=admin_id,
        db=mock_db
    )
    
    assert len(result) == 2


@pytest.mark.asyncio
async def test_get_activity_assignments_activity_not_found():
    """Test: 404 when activity doesn't exist."""
    activity_id = uuid4()
    admin_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.get_activity_assignments(
            activity_id=activity_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_get_activity_assignments_by_another_admin():
    """Test: an admin sees the assignments of an activity another admin created."""
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = uuid4()
    mock_assignment = MagicMock(spec=ActivityAssignment)
    
    mock_db = AsyncMock()
    activity_result = MagicMock()
    activity_result.scalar_one_or_none.return_value = mock_activity
    assignments_result = MagicMock()
    assignments_result.scalars.return_value.unique.return_value.all.return_value = [mock_assignment]
    mock_db.execute.side_effect = [activity_result, assignments_result]
    
    result = await activity_assignment_service.get_activity_assignments(
        activity_id=uuid4(),
        admin_id=uuid4(),
        db=mock_db
    )
    
    assert result == [mock_assignment]


@pytest.mark.asyncio
async def test_get_activity_assignments_empty():
    """Test: Returns empty list when no assignments exist."""
    activity_id = uuid4()
    admin_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = admin_id
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalar_one_or_none.return_value = mock_activity
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result = await activity_assignment_service.get_activity_assignments(
        activity_id=activity_id,
        admin_id=admin_id,
        db=mock_db
    )
    
    assert result == []


# ============================================================================
# GET_MEMBER_ASSIGNMENTS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_member_assignments_success():
    """Test: Member retrieves their assignments with pagination."""
    member_id = uuid4()
    
    mock_assignment1 = MagicMock(spec=ActivityAssignment)
    mock_assignment1.activity = MagicMock(spec=Activity)
    
    mock_assignment2 = MagicMock(spec=ActivityAssignment)
    mock_assignment2.activity = MagicMock(spec=Activity)
    
    mock_db = AsyncMock()
    
    # First execute for count
    mock_result1 = MagicMock()
    mock_result1.scalars.return_value.all.return_value = [mock_assignment1, mock_assignment2]
    
    # Second execute for paginated results
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = [
        mock_assignment1, mock_assignment2
    ]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result, total = await activity_assignment_service.get_member_assignments(
        member_id=member_id,
        db=mock_db,
        page=1,
        page_size=20
    )
    
    assert len(result) == 2
    assert total == 2


@pytest.mark.asyncio
async def test_get_member_assignments_empty():
    """Test: Returns empty list when member has no assignments."""
    member_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalars.return_value.all.return_value = []
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = []
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result, total = await activity_assignment_service.get_member_assignments(
        member_id=member_id,
        db=mock_db
    )
    
    assert result == []
    assert total == 0


@pytest.mark.asyncio
async def test_get_member_assignments_pagination_page1():
    """Test: Pagination calculation for page 1."""
    member_id = uuid4()
    
    assignments = [MagicMock(spec=ActivityAssignment) for _ in range(5)]
    for a in assignments:
        a.activity = MagicMock(spec=Activity)
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalars.return_value.all.return_value = assignments
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = assignments[:3]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result, total = await activity_assignment_service.get_member_assignments(
        member_id=member_id,
        db=mock_db,
        page=1,
        page_size=3
    )
    
    assert len(result) == 3
    assert total == 5


@pytest.mark.asyncio
async def test_get_member_assignments_pagination_page2():
    """Test: Pagination calculation for page 2 with correct offset."""
    member_id = uuid4()
    
    assignments = [MagicMock(spec=ActivityAssignment) for _ in range(25)]
    for a in assignments:
        a.activity = MagicMock(spec=Activity)
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalars.return_value.all.return_value = assignments
    
    mock_result2 = MagicMock()
    # Page 2 with size 10: offset = (2-1)*10 = 10
    mock_result2.scalars.return_value.unique.return_value.all.return_value = assignments[10:20]
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result, total = await activity_assignment_service.get_member_assignments(
        member_id=member_id,
        db=mock_db,
        page=2,
        page_size=10
    )
    
    assert len(result) == 10
    assert total == 25


@pytest.mark.asyncio
async def test_get_member_assignments_default_pagination():
    """Test: Default pagination values (page=1, page_size=20)."""
    member_id = uuid4()
    
    assignments = [MagicMock(spec=ActivityAssignment) for _ in range(15)]
    for a in assignments:
        a.activity = MagicMock(spec=Activity)
    
    mock_db = AsyncMock()
    mock_result1 = MagicMock()
    mock_result1.scalars.return_value.all.return_value = assignments
    
    mock_result2 = MagicMock()
    mock_result2.scalars.return_value.unique.return_value.all.return_value = assignments
    
    mock_db.execute.side_effect = [mock_result1, mock_result2]
    
    result, total = await activity_assignment_service.get_member_assignments(
        member_id=member_id,
        db=mock_db
    )
    
    assert len(result) == 15
    assert total == 15


# ============================================================================
# GET_ASSIGNMENT Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_assignment_success_member_view():
    """Test: Member retrieves their own assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    result = await activity_assignment_service.get_assignment(
        assignment_id=assignment_id,
        user_id=member_id,
        user_role="member",
        db=mock_db
    )
    
    assert result.id == assignment_id


@pytest.mark.asyncio
async def test_get_assignment_success_admin_view():
    """Test: Admin retrieves assignment for activity they created."""
    assignment_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = admin_id
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    result = await activity_assignment_service.get_assignment(
        assignment_id=assignment_id,
        user_id=admin_id,
        user_role="admin",
        db=mock_db
    )
    
    assert result.id == assignment_id


@pytest.mark.asyncio
async def test_get_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    user_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.get_assignment(
            assignment_id=assignment_id,
            user_id=user_id,
            user_role="member",
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_get_assignment_unauthorized_member():
    """Test: 404 when member tries to view someone else's assignment."""
    assignment_id = uuid4()
    member_id = uuid4()
    other_member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = other_member_id
    mock_assignment.activity = mock_activity
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.get_assignment(
            assignment_id=assignment_id,
            user_id=member_id,
            user_role="member",
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_get_assignment_by_another_admin():
    """Test: an admin can open an assignment for an activity another admin created."""
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.user_id = uuid4()
    mock_assignment.activity = MagicMock(spec=Activity, created_by=uuid4())
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    result = await activity_assignment_service.get_assignment(
        assignment_id=uuid4(),
        user_id=uuid4(),
        user_role="admin",
        db=mock_db
    )
    
    assert result is mock_assignment


# ============================================================================
# REMOVE_ASSIGNMENT Tests
# ============================================================================

@pytest.mark.asyncio
async def test_remove_assignment_success():
    """Test: Admin successfully removes assignment in ASSIGNED status."""
    assignment_id = uuid4()
    admin_id = uuid4()
    activity_id = uuid4()
    member_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = activity_id
    mock_activity.created_by = admin_id
    mock_activity.title = "Test Activity"
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.activity = mock_activity
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock):
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    mock_db.delete.assert_called_once_with(mock_assignment)
    mock_db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_remove_assignment_not_found():
    """Test: 404 when assignment doesn't exist."""
    assignment_id = uuid4()
    admin_id = uuid4()
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_remove_assignment_by_another_admin():
    """Test: an admin can remove an assignment from another admin's activity."""
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.activity = MagicMock(spec=Activity, created_by=uuid4())
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    await activity_assignment_service.remove_assignment(
        assignment_id=uuid4(),
        admin_id=uuid4(),
        db=mock_db
    )
    
    mock_db.delete.assert_awaited_once_with(mock_assignment)


@pytest.mark.asyncio
async def test_remove_assignment_already_in_progress():
    """Test: 409 when assignment is IN_PROGRESS (started)."""
    assignment_id = uuid4()
    admin_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = admin_id
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.activity = mock_activity
    mock_assignment.status = AssignmentStatus.IN_PROGRESS
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "ASSIGNMENT_STARTED"


@pytest.mark.asyncio
async def test_remove_assignment_under_review():
    """Test: 409 when assignment is UNDER_REVIEW."""
    assignment_id = uuid4()
    admin_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = admin_id
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.activity = mock_activity
    mock_assignment.status = AssignmentStatus.UNDER_REVIEW
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_remove_assignment_verified():
    """Test: 409 when assignment is VERIFIED."""
    assignment_id = uuid4()
    admin_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.created_by = admin_id
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.activity = mock_activity
    mock_assignment.status = AssignmentStatus.VERIFIED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_remove_assignment_audit_logging():
    """Test: Audit event is recorded when assignment is removed."""
    assignment_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    activity_id = uuid4()
    
    mock_activity = MagicMock(spec=Activity)
    mock_activity.id = activity_id
    mock_activity.created_by = admin_id
    mock_activity.title = "Audit Test Activity"
    
    mock_assignment = MagicMock(spec=ActivityAssignment)
    mock_assignment.id = assignment_id
    mock_assignment.user_id = member_id
    mock_assignment.activity = mock_activity
    mock_assignment.status = AssignmentStatus.ASSIGNED
    
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_db.execute.return_value = mock_result
    
    with patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        await activity_assignment_service.remove_assignment(
            assignment_id=assignment_id,
            admin_id=admin_id,
            db=mock_db
        )
    
    # Verify audit was called
    mock_audit.assert_called_once()
    # Verify the call included the member_id
    call_kwargs = mock_audit.call_args[1]
    assert call_kwargs['user_id'] == member_id
    assert call_kwargs['actor_id'] == admin_id
