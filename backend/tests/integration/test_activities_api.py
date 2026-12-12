"""Integration tests for activities API endpoints."""

import pytest
from uuid import uuid4
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from app.main import app
from app.core.database import get_db
from app.core.security import create_access_token


@pytest.fixture
async def admin_token(test_admin_user):
    """Create JWT token for admin user."""
    token = create_access_token(data={"sub": str(test_admin_user.id)})
    return token


@pytest.fixture
async def member_token(test_member_user):
    """Create JWT token for member user."""
    token = create_access_token(data={"sub": str(test_member_user.id)})
    return token


@pytest.fixture
async def override_get_db(test_db):
    """Override get_db dependency to use test database."""
    async def _override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_create_activity_as_admin(test_admin_user, admin_token, override_get_db):
    """Test POST /activities - Create activity as admin."""
    user = test_admin_user
    token = admin_token
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Test Activity",
                "description": "Test description",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Activity"
    assert data["status"] == "DRAFT"
    assert data["priority"] == "HIGH"
    assert data["created_by"] == str(user.id)


@pytest.mark.asyncio
async def test_create_activity_as_member_fails(member_token, override_get_db):
    """Test POST /activities - Reject non-admin user (403)."""
    token = member_token
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Unauthorized Activity",
                "description": "Should fail",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_activity_with_invalid_session(admin_token, override_get_db):
    """Test POST /activities with non-existent session_id returns 404."""
    token = admin_token
    fake_session_id = str(uuid4())
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activities",
            json={
                "session_id": fake_session_id,
                "title": "Bad Activity",
                "description": "Invalid session",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "SESSION_NOT_FOUND"


@pytest.mark.asyncio
async def test_list_activities_as_admin(test_admin_user, admin_token, override_get_db):
    """Test GET /activities - List activities as admin."""
    user = test_admin_user
    token = admin_token
    
    # Create two activities first
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Activity 1",
                "description": "First",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Activity 2",
                "description": "Second",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # List activities
        response = await client.get(
            "/activities",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all(item["created_by"] == str(user.id) for item in data)


@pytest.mark.asyncio
async def test_list_activities_as_member(member_token, override_get_db):
    """Test GET /activities - List activities as member (empty for M12)."""
    token = member_token
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/activities",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data == []


@pytest.mark.asyncio
async def test_list_activities_with_session_filter(test_session, admin_token, override_get_db):
    """Test GET /activities?session_id=X - Filter by session."""
    session = test_session
    token = admin_token
    
    # Create one activity with session, one without
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": str(session.id),
                "title": "Session Activity",
                "description": "Has session",
                "category": "Event",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Independent Activity",
                "description": "No session",
                "category": "General",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by session
        response = await client.get(
            f"/activities?session_id={session.id}",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["session_id"] == str(session.id)


@pytest.mark.asyncio
async def test_get_activity_by_id(admin_token, override_get_db):
    """Test GET /activities/{id} - Get specific activity."""
    token = admin_token
    
    # Create activity first
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Single Activity",
                "description": "To retrieve",
                "category": "Testing",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        # Get it
        response = await client.get(
            f"/activities/{activity_id}",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == activity_id
    assert data["title"] == "Single Activity"


@pytest.mark.asyncio
async def test_get_activity_not_found(admin_token, override_get_db):
    """Test GET /activities/{id} - 404 for invalid ID."""
    token = admin_token
    fake_id = str(uuid4())
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/activities/{fake_id}",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "ACTIVITY_NOT_FOUND"


@pytest.mark.asyncio
async def test_patch_published_activity_is_refused(admin_token, override_get_db):
    """Test PATCH /activities/{id} - FR-31: only drafts are editable."""
    token = admin_token
    
    # Create activity first
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Test Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        await client.post(
            f"/activities/{activity_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        response = await client.patch(
            f"/activities/{activity_id}",
            json={"title": "New Title"},
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_publish_activity_success(admin_token, override_get_db):
    """Test POST /activities/{id}/publish - Publish DRAFT activity."""
    token = admin_token
    # Create DRAFT activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "To Publish",
                "description": "Will be published",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        assert create_response.json()["status"] == "DRAFT"
        
        # Publish it
        response = await client.post(
            f"/activities/{activity_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PUBLISHED"
    assert data["id"] == activity_id


@pytest.mark.asyncio
async def test_publish_activity_invalid_state(admin_token, override_get_db):
    """Test POST /activities/{id}/publish - Cannot publish non-DRAFT activity."""
    token = admin_token
    # Create and publish activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Already Published",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        await client.post(
            f"/activities/{activity_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Try to publish again
        response = await client.post(
            f"/activities/{activity_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.asyncio
async def test_cancel_activity_success(admin_token, override_get_db):
    """Test POST /activities/{id}/cancel - Cancel activity with reason."""
    token = admin_token
    # Create activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "To Cancel",
                "description": "Will be cancelled",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        # Cancel it
        response = await client.post(
            f"/activities/{activity_id}/cancel?reason=Weather+conditions",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "CANCELLED"
    assert data["cancelled_reason"] == "Weather conditions"
    assert data["cancelled_at"] is not None


@pytest.mark.asyncio
async def test_cancel_activity_already_cancelled(admin_token, override_get_db):
    """Test POST /activities/{id}/cancel - Cannot cancel already cancelled activity."""
    token = admin_token
    # Create and cancel activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Already Cancelled",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        await client.post(
            f"/activities/{activity_id}/cancel?reason=First+cancel",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Try to cancel again
        response = await client.post(
            f"/activities/{activity_id}/cancel?reason=Second+cancel",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.asyncio
async def test_archive_activity_success(admin_token, override_get_db):
    """Test POST /activities/{id}/archive - Archive activity."""
    token = admin_token
    # Create and publish activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "To Archive",
                "description": "Will be archived",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        await client.post(
            f"/activities/{activity_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Archive it
        response = await client.post(
            f"/activities/{activity_id}/archive",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ARCHIVED"
    assert data["archived_at"] is not None


@pytest.mark.asyncio
async def test_archive_cancelled_activity(admin_token, override_get_db):
    """Test POST /activities/{id}/archive - a cancelled activity can be archived."""
    token = admin_token
    # Create and cancel activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_response = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Cancelled Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity_id = create_response.json()["id"]
        
        await client.post(
            f"/activities/{activity_id}/cancel?reason=Cancelled",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Try to archive
        response = await client.post(
            f"/activities/{activity_id}/archive",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    assert response.json()["status"] == "ARCHIVED"


# ============================================================================
# Tests for NEW Session-Scoped Activity Discovery
# ============================================================================

@pytest.mark.asyncio
async def test_get_session_activities_as_member_published_only(
    test_session, test_admin_user, test_member_user, member_token, override_get_db, test_db
):
    """Test GET /sessions/{id}/activities - Member sees only published activities."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create activities with different statuses
    draft_activity = Activity(
        session_id=test_session.id,
        title="Draft Activity",
        description="Should not be visible to member",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.DRAFT,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    published_activity = Activity(
        session_id=test_session.id,
        title="Published Activity",
        description="Should be visible to member",
        category="testing",
        priority=ActivityPriority.HIGH,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(draft_activity)
    test_db.add(published_activity)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/sessions/{test_session.id}/activities",
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    
    # Member should see only published activity
    assert len(data) == 1
    assert data[0]["title"] == "Published Activity"
    assert data[0]["status"] == "PUBLISHED"


@pytest.mark.asyncio
async def test_get_session_activities_as_admin_all_statuses(
    test_session, test_admin_user, admin_token, override_get_db, test_db
):
    """Test GET /sessions/{id}/activities - Admin sees all activities."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create activities with different statuses
    draft_activity = Activity(
        session_id=test_session.id,
        title="Draft Activity",
        description="Admin can see this",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.DRAFT,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    published_activity = Activity(
        session_id=test_session.id,
        title="Published Activity",
        description="Admin can see this too",
        category="testing",
        priority=ActivityPriority.HIGH,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(draft_activity)
    test_db.add(published_activity)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/sessions/{test_session.id}/activities",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    
    # Admin should see both activities
    assert len(data) == 2
    titles = {activity["title"] for activity in data}
    assert "Draft Activity" in titles
    assert "Published Activity" in titles


@pytest.mark.asyncio
async def test_get_session_activities_nonexistent_session(member_token, override_get_db):
    """Test GET /sessions/{id}/activities - Returns 404 for non-existent session."""
    fake_session_id = str(uuid4())
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/sessions/{fake_session_id}/activities",
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "SESSION_NOT_FOUND"


# ============================================================================
# Tests for NEW Member Activity Selection (Choose)
# ============================================================================

@pytest.mark.asyncio
async def test_choose_activity_as_member_success(
    test_session, test_admin_user, test_member_user, member_token, override_get_db, test_db
):
    """Test POST /activities/{id}/choose - Member successfully chooses published activity."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create published activity
    activity = Activity(
        session_id=test_session.id,
        title="Choosable Activity",
        description="Member can choose this",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{activity.id}/choose",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 201
    data = response.json()
    
    # Verify assignment created
    assert data["activity_id"] == str(activity.id)
    assert data["user_id"] == str(test_member_user.id)
    assert data["assigned_by"] == str(test_member_user.id)  # Self-assignment
    assert data["status"] == "ASSIGNED"


@pytest.mark.asyncio
async def test_choose_activity_as_admin_forbidden(
    test_session, test_admin_user, admin_token, override_get_db, test_db
):
    """Test POST /activities/{id}/choose - Admin cannot use this endpoint (403)."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create published activity
    activity = Activity(
        session_id=test_session.id,
        title="Admin Cannot Choose",
        description="Admin forbidden",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{activity.id}/choose",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
    
    assert response.status_code == 403
    data = response.json()
    assert data["detail"]["code"] == "INSUFFICIENT_PERMISSIONS"


@pytest.mark.asyncio
async def test_choose_activity_duplicate_409(
    test_session, test_admin_user, test_member_user, member_token, override_get_db, test_db
):
    """Test POST /activities/{id}/choose - Returns 409 for duplicate choice."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
    from datetime import datetime, timezone
    
    # Create published activity
    activity = Activity(
        session_id=test_session.id,
        title="Already Chosen",
        description="Duplicate test",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    # Create existing assignment
    assignment = ActivityAssignment(
        activity_id=activity.id,
        user_id=test_member_user.id,
        assigned_by=test_member_user.id,
        status=AssignmentStatus.ASSIGNED,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(assignment)
    await test_db.commit()
    
    # Try to choose again
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{activity.id}/choose",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "ALREADY_ASSIGNED"


@pytest.mark.asyncio
async def test_choose_activity_not_published_409(
    test_session, test_admin_user, test_member_user, member_token, override_get_db, test_db
):
    """Test POST /activities/{id}/choose - Returns 409 for draft activity."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create draft activity
    activity = Activity(
        session_id=test_session.id,
        title="Draft Activity",
        description="Not published yet",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.DRAFT,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{activity.id}/choose",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "ACTIVITY_NOT_PUBLISHED"


@pytest.mark.asyncio
async def test_choose_activity_no_session_409(
    test_admin_user, test_member_user, member_token, override_get_db, test_db
):
    """Test POST /activities/{id}/choose - Returns 409 for activity without session."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from datetime import datetime, timezone
    
    # Create standalone activity (no session_id)
    activity = Activity(
        session_id=None,  # No session
        title="Standalone Activity",
        description="Not linked to session",
        category="testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{activity.id}/choose",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "ACTIVITY_NOT_IN_SESSION"


@pytest.mark.asyncio
async def test_choose_activity_nonexistent_404(member_token, override_get_db):
    """Test POST /activities/{id}/choose - Returns 404 for non-existent activity."""
    fake_activity_id = str(uuid4())
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activities/{fake_activity_id}/choose",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "ACTIVITY_NOT_FOUND"



# ============================================================================
# Tests for Task 17: FR-31 - Restrict activity edits to DRAFT state only
# ============================================================================

# ============================================================================
# Tests for Task 18: FR-60-63 - Implement search/filter parameters
# ============================================================================

@pytest.mark.asyncio
async def test_list_activities_filter_by_title(admin_token, override_get_db):
    """Test GET /activities?title=X - Filter by title (fuzzy search)."""
    token = admin_token
    
    # Create activities with different titles
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Cleanup Event",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Community Cleanup",
                "description": "Test",
                "category": "Testing",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Building Repair",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by title containing "Cleanup"
        response = await client.get(
            "/activities?title=Cleanup",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    titles = [activity["title"] for activity in data]
    assert "Cleanup Event" in titles
    assert "Community Cleanup" in titles
    assert "Building Repair" not in titles


@pytest.mark.asyncio
async def test_list_activities_filter_by_category(admin_token, override_get_db):
    """Test GET /activities?category=X - Filter by category (exact match)."""
    token = admin_token
    
    # Create activities with different categories
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Outdoor Cleanup",
                "description": "Test",
                "category": "Cleaning",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Paint Building",
                "description": "Test",
                "category": "Maintenance",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Sweep Park",
                "description": "Test",
                "category": "Cleaning",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by category "Cleaning"
        response = await client.get(
            "/activities?category=Cleaning",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all(activity["category"] == "Cleaning" for activity in data)


@pytest.mark.asyncio
async def test_list_activities_filter_by_priority(admin_token, override_get_db):
    """Test GET /activities?priority=X - Filter by priority (exact match)."""
    token = admin_token
    
    # Create activities with different priorities
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Urgent Fix",
                "description": "Test",
                "category": "Testing",
                "priority": "CRITICAL"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Important Task",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Normal Task",
                "description": "Test",
                "category": "Testing",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by priority "HIGH"
        response = await client.get(
            "/activities?priority=HIGH",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Important Task"
    assert data[0]["priority"] == "HIGH"


@pytest.mark.asyncio
async def test_list_activities_filter_by_status(admin_token, override_get_db):
    """Test GET /activities?status=X - Filter by status (exact match)."""
    token = admin_token
    
    # Create activities with different statuses
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create DRAFT activity
        create_resp1 = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Draft Task",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity1_id = create_resp1.json()["id"]
        
        # Create PUBLISHED activity
        create_resp2 = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Published Task",
                "description": "Test",
                "category": "Testing",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        activity2_id = create_resp2.json()["id"]
        
        await client.post(
            f"/activities/{activity2_id}/publish",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by status "PUBLISHED"
        response = await client.get(
            "/activities?status=PUBLISHED",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Published Task"
    assert data[0]["status"] == "PUBLISHED"


@pytest.mark.asyncio
async def test_list_activities_filter_by_assigned_member(admin_token, member_token, test_member_user, override_get_db, test_db):
    """Test GET /activities?assigned_member=X - Filter by assigned member."""
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
    from datetime import datetime, timezone
    from uuid import UUID
    
    admin_tok = admin_token
    
    # Create multiple activities
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_resp1 = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Assigned Activity 1",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {admin_tok}"}
        )
        activity1_id = UUID(create_resp1.json()["id"])
        
        create_resp2 = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Assigned Activity 2",
                "description": "Test",
                "category": "Testing",
                "priority": "MEDIUM"
            },
            headers={"Authorization": f"Bearer {admin_tok}"}
        )
        activity2_id = UUID(create_resp2.json()["id"])
        
        create_resp3 = await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Unassigned Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {admin_tok}"}
        )
        activity3_id = UUID(create_resp3.json()["id"])
    
    # Manually assign activities to member
    activity1 = await test_db.execute(
        select(Activity).where(Activity.id == activity1_id)
    )
    activity1 = activity1.scalar_one()
    
    activity2 = await test_db.execute(
        select(Activity).where(Activity.id == activity2_id)
    )
    activity2 = activity2.scalar_one()
    
    assignment1 = ActivityAssignment(
        activity_id=activity1.id,
        user_id=test_member_user.id,
        assigned_by=test_member_user.id,
        status=AssignmentStatus.ASSIGNED,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    assignment2 = ActivityAssignment(
        activity_id=activity2.id,
        user_id=test_member_user.id,
        assigned_by=test_member_user.id,
        status=AssignmentStatus.ASSIGNED,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    test_db.add(assignment1)
    test_db.add(assignment2)
    await test_db.commit()
    
    # Filter by assigned member
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/activities?assigned_member={test_member_user.id}",
            headers={"Authorization": f"Bearer {admin_tok}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    titles = {activity["title"] for activity in data}
    assert "Assigned Activity 1" in titles
    assert "Assigned Activity 2" in titles
    assert "Unassigned Activity" not in titles


@pytest.mark.asyncio
async def test_list_activities_combine_filters(admin_token, override_get_db):
    """Test GET /activities with multiple filters combined - All filters work together."""
    token = admin_token
    
    # Create activities
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Activity 1: title=Cleanup, category=Maintenance, priority=HIGH, status=DRAFT
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Cleanup Building",
                "description": "Test",
                "category": "Maintenance",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Activity 2: title=Cleanup, category=Maintenance, priority=LOW, status=DRAFT
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Cleanup Park",
                "description": "Test",
                "category": "Maintenance",
                "priority": "LOW"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Activity 3: title=Cleanup, category=Other, priority=HIGH, status=DRAFT
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Cleanup Area",
                "description": "Test",
                "category": "Other",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Activity 4: title=Build, category=Maintenance, priority=HIGH, status=DRAFT
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Build Fence",
                "description": "Test",
                "category": "Maintenance",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by title AND category AND priority
        response = await client.get(
            "/activities?title=Cleanup&category=Maintenance&priority=HIGH",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Cleanup Building"
    assert data[0]["category"] == "Maintenance"
    assert data[0]["priority"] == "HIGH"


@pytest.mark.asyncio
async def test_list_activities_invalid_priority_filter(admin_token, override_get_db):
    """Test GET /activities?priority=INVALID - Returns empty list for invalid priority."""
    token = admin_token
    
    # Create an activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Test Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by invalid priority
        response = await client.get(
            "/activities?priority=SUPER_URGENT",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 0


@pytest.mark.asyncio
async def test_list_activities_invalid_status_filter(admin_token, override_get_db):
    """Test GET /activities?status=INVALID - Returns empty list for invalid status."""
    token = admin_token
    
    # Create an activity
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Test Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by invalid status
        response = await client.get(
            "/activities?status=INVALID_STATUS",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 0


@pytest.mark.asyncio
async def test_list_activities_case_insensitive_title(admin_token, override_get_db):
    """Test GET /activities?title=X - Title filter is case-insensitive."""
    token = admin_token
    
    # Create activity with mixed case title
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "CleanUp Meeting",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter with different case
        response = await client.get(
            "/activities?title=cleanup",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "CleanUp Meeting"


@pytest.mark.asyncio
async def test_list_activities_session_and_filters(test_session, admin_token, override_get_db):
    """Test GET /activities?session_id=X&title=Y - Session filter works with other filters."""
    token = admin_token
    
    # Create activities with and without session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/activities",
            json={
                "session_id": str(test_session.id),
                "title": "Session Cleanup",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": None,
                "title": "Session Cleanup",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        await client.post(
            "/activities",
            json={
                "session_id": str(test_session.id),
                "title": "Other Activity",
                "description": "Test",
                "category": "Testing",
                "priority": "HIGH"
            },
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Filter by session and title
        response = await client.get(
            f"/activities?session_id={test_session.id}&title=Cleanup",
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["session_id"] == str(test_session.id)
    assert data[0]["title"] == "Session Cleanup"
