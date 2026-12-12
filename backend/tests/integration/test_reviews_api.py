"""Integration tests for activity review API."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence, EvidenceType


@pytest.fixture
async def override_get_db(test_db):
    """Override get_db dependency to use test database."""
    async def _override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def test_activity(test_db, test_admin_user, override_get_db):
    """Create a published test activity."""
    activity = Activity(
        id=uuid4(),
        title="Test Review Activity",
        description="Test activity for review testing",
        category="Testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    return activity


@pytest.fixture
async def test_assignment_under_review(test_db, test_activity, test_member_user, test_admin_user, override_get_db):
    """Create a test assignment in UNDER_REVIEW status with progress and evidence."""
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=test_activity.id,
        user_id=test_member_user.id,
        assigned_by=test_admin_user.id,
        status=AssignmentStatus.UNDER_REVIEW,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    await test_db.refresh(assignment)
    
    # Add progress update
    progress = ProgressUpdate(
        id=uuid4(),
        assignment_id=assignment.id,
        title="Completed setup",
        description="Setup is done",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(progress)
    await test_db.commit()
    await test_db.refresh(progress)
    
    # Add evidence
    evidence = Evidence(
        id=uuid4(),
        progress_update_id=progress.id,
        evidence_type=EvidenceType.PHOTO,
        file_path="/media/test.jpg",
        file_size_bytes=1024,
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(evidence)
    await test_db.commit()
    
    return assignment


@pytest.fixture
async def admin_token(test_admin_user):
    """Create admin JWT token."""
    return create_access_token({"sub": str(test_admin_user.id)})


@pytest.fixture
async def member_token(test_member_user):
    """Create member JWT token."""
    return create_access_token({"sub": str(test_member_user.id)})


@pytest.mark.asyncio
async def test_get_pending_reviews_success(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test getting pending reviews as admin."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/reviews/pending",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]["items"]) >= 1
        
        # Check the pending review structure
        item = data["data"]["items"][0]
        assert "assignment_id" in item
        assert "activity_title" in item
        assert "member_name" in item
        assert "submitted_at" in item


@pytest.mark.asyncio
async def test_get_pending_reviews_member_forbidden(test_db, test_assignment_under_review, member_token, override_get_db):
    """Test that members cannot access pending reviews."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/reviews/pending",
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_review_details_success(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test getting review details as admin."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reviews/{test_assignment_under_review.id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["assignment_id"] == str(test_assignment_under_review.id)
        assert "activity" in data["data"]
        assert "progress_updates" in data["data"]
        assert len(data["data"]["progress_updates"]) >= 1


@pytest.mark.asyncio
async def test_verify_activity_success(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test verifying an activity successfully."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{test_assignment_under_review.id}/verify",
            json={"remarks": "Great work!"},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["status"] == "VERIFIED"


@pytest.mark.asyncio
async def test_verify_activity_without_remarks(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test verifying an activity without remarks (optional)."""
    # Create new assignment for this test
    activity = Activity(
        id=uuid4(),
        title="Another Test Activity",
        description="Test",
        category="Testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_assignment_under_review.assigned_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=activity.id,
        user_id=test_assignment_under_review.user_id,
        assigned_by=test_assignment_under_review.assigned_by,
        status=AssignmentStatus.UNDER_REVIEW,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{assignment.id}/verify",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["status"] == "VERIFIED"


@pytest.mark.asyncio
async def test_request_changes_success(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test requesting changes successfully."""
    # Create new assignment for this test
    activity = Activity(
        id=uuid4(),
        title="Another Test Activity 2",
        description="Test",
        category="Testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_assignment_under_review.assigned_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=activity.id,
        user_id=test_assignment_under_review.user_id,
        assigned_by=test_assignment_under_review.assigned_by,
        status=AssignmentStatus.UNDER_REVIEW,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{assignment.id}/needs-changes",
            json={"remarks": "Please add more photos of the completed work."},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["status"] == "NEEDS_CHANGES"


@pytest.mark.asyncio
async def test_request_changes_without_remarks(test_db, test_assignment_under_review, admin_token, override_get_db):
    """Test that requesting changes without remarks fails."""
    # Create new assignment for this test
    activity = Activity(
        id=uuid4(),
        title="Another Test Activity 3",
        description="Test",
        category="Testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_assignment_under_review.assigned_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=activity.id,
        user_id=test_assignment_under_review.user_id,
        assigned_by=test_assignment_under_review.assigned_by,
        status=AssignmentStatus.UNDER_REVIEW,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{assignment.id}/needs-changes",
            json={"remarks": ""},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        # Pydantic validation catches empty string and returns 422
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_verify_non_under_review_assignment(test_db, test_activity, test_member_user, test_admin_user, admin_token, override_get_db):
    """Test that verifying an assignment not in UNDER_REVIEW status fails."""
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=test_activity.id,
        user_id=test_member_user.id,
        assigned_by=test_admin_user.id,
        status=AssignmentStatus.IN_PROGRESS,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{assignment.id}/verify",
            json={"remarks": "Good job!"},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 400


@pytest.mark.asyncio
async def test_get_review_history_success(test_db, admin_token, override_get_db):
    """Test getting review history as admin."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/reviews/history",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "items" in data["data"]


@pytest.mark.asyncio
async def test_member_cannot_verify(test_db, test_assignment_under_review, member_token, override_get_db):
    """Test that members cannot verify activities."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{test_assignment_under_review.id}/verify",
            json={"remarks": "Good work!"},
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_member_cannot_request_changes(test_db, test_assignment_under_review, member_token, override_get_db):
    """Test that members cannot request changes."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/reviews/{test_assignment_under_review.id}/needs-changes",
            json={"remarks": "Need more photos"},
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403
