"""Integration tests for activity templates API."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.activity_template import ActivityTemplate, ActivityTemplateItem


@pytest.fixture
async def override_get_db(test_db):
    """Override get_db dependency to use test database."""
    async def _override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def test_template(test_db, test_admin_user, override_get_db):
    """Create a test template."""
    now = datetime.now(timezone.utc)
    template = ActivityTemplate(
        id=uuid4(),
        name="Workshop Template",
        event_type="Workshop",
        created_by=test_admin_user.id,
        created_at=now,
        updated_at=now
    )
    test_db.add(template)
    await test_db.commit()
    await test_db.refresh(template)
    
    # Add template items
    items_data = [
        {"title": "Stage Setup", "category": "Logistics", "priority": "HIGH", "display_order": 1},
        {"title": "Photography", "category": "Media", "priority": "MEDIUM", "display_order": 2},
        {"title": "Registration", "category": "Admin", "priority": "CRITICAL", "display_order": 3},
    ]
    
    for item_data in items_data:
        item = ActivityTemplateItem(
            id=uuid4(),
            template_id=template.id,
            title=item_data["title"],
            description=f"Description for {item_data['title']}",
            category=item_data["category"],
            priority=item_data["priority"],
            display_order=item_data["display_order"],
            created_at=now
        )
        test_db.add(item)
    
    await test_db.commit()
    return template


@pytest.fixture
async def admin_token(test_admin_user):
    """Create admin JWT token."""
    return create_access_token({"sub": str(test_admin_user.id)})


@pytest.fixture
async def member_token(test_member_user):
    """Create member JWT token."""
    return create_access_token({"sub": str(test_member_user.id)})


@pytest.mark.asyncio
async def test_create_template_success(test_db, admin_token, override_get_db):
    """Test creating a template successfully."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activity-templates",
            json={
                "name": "Conference Template",
                "event_type": "Conference",
                "items": [
                    {
                        "title": "Venue Setup",
                        "description": "Setup conference venue",
                        "category": "Logistics",
                        "priority": "HIGH",
                        "display_order": 1
                    },
                    {
                        "title": "Speaker Coordination",
                        "description": "Coordinate with speakers",
                        "category": "Communication",
                        "priority": "CRITICAL",
                        "display_order": 2
                    }
                ]
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert "template_id" in data["data"]


@pytest.mark.asyncio
async def test_create_template_duplicate_name(test_db, test_template, admin_token, override_get_db):
    """Test creating a template with duplicate name in same event type fails."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activity-templates",
            json={
                "name": "Workshop Template",  # Same as test_template
                "event_type": "Workshop",
                "items": [
                    {
                        "title": "Test Activity",
                        "category": "Testing",
                        "priority": "MEDIUM",
                        "display_order": 1
                    }
                ]
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 409


@pytest.mark.asyncio
async def test_create_template_same_name_different_event_type(test_db, test_template, admin_token, override_get_db):
    """Test creating a template with same name but different event type succeeds."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activity-templates",
            json={
                "name": "Workshop Template",  # Same name
                "event_type": "Seminar",  # Different event type
                "items": [
                    {
                        "title": "Test Activity",
                        "category": "Testing",
                        "priority": "MEDIUM",
                        "display_order": 1
                    }
                ]
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 201


@pytest.mark.asyncio
async def test_create_template_member_forbidden(test_db, member_token, override_get_db):
    """Test that members cannot create templates."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/activity-templates",
            json={
                "name": "Test Template",
                "event_type": "Test",
                "items": [
                    {
                        "title": "Test Activity",
                        "category": "Testing",
                        "priority": "MEDIUM",
                        "display_order": 1
                    }
                ]
            },
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_templates_success(test_db, test_template, admin_token, override_get_db):
    """Test getting all templates."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/activity-templates",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]["items"]) >= 1
        
        # Check template structure
        item = data["data"]["items"][0]
        assert "template_id" in item
        assert "name" in item
        assert "event_type" in item
        assert "activities" in item
        assert "created_at" in item


@pytest.mark.asyncio
async def test_get_templates_with_event_type_filter(test_db, test_template, admin_token, override_get_db):
    """Test filtering templates by event type."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/activity-templates?event_type=Workshop",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        
        # All returned templates should be Workshop type
        for item in data["data"]["items"]:
            assert item["event_type"] == "Workshop"


@pytest.mark.asyncio
async def test_get_template_details_success(test_db, test_template, admin_token, override_get_db):
    """Test getting template details."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/activity-templates/{test_template.id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["template_id"] == str(test_template.id)
        assert data["data"]["name"] == "Workshop Template"
        assert data["data"]["event_type"] == "Workshop"
        assert len(data["data"]["activities"]) == 3
        
        # Check activities are sorted by display_order
        activities = data["data"]["activities"]
        assert activities[0]["title"] == "Stage Setup"
        assert activities[1]["title"] == "Photography"
        assert activities[2]["title"] == "Registration"


@pytest.mark.asyncio
async def test_get_template_not_found(test_db, admin_token, override_get_db):
    """Test getting non-existent template returns 404."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/activity-templates/{uuid4()}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_template_success(test_db, test_template, admin_token, override_get_db):
    """Test updating a template successfully."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            f"/activity-templates/{test_template.id}",
            json={
                "name": "Updated Workshop Template"
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


@pytest.mark.asyncio
async def test_update_template_items(test_db, test_template, admin_token, override_get_db):
    """Test updating template items."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            f"/activity-templates/{test_template.id}",
            json={
                "items": [
                    {
                        "title": "New Activity 1",
                        "category": "New Category",
                        "priority": "HIGH",
                        "display_order": 1
                    },
                    {
                        "title": "New Activity 2",
                        "category": "Another Category",
                        "priority": "LOW",
                        "display_order": 2
                    }
                ]
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        
        # Verify items were updated
        get_response = await client.get(
            f"/activity-templates/{test_template.id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert get_response.status_code == 200
        data = get_response.json()
        assert len(data["data"]["activities"]) == 2
        assert data["data"]["activities"][0]["title"] == "New Activity 1"


@pytest.mark.asyncio
async def test_update_template_by_another_admin(test_db, test_template, override_get_db):
    """Test that any admin can update any template."""
    # Create a different admin user
    from app.models.user import User, UserRole
    
    other_admin = User(
        id=uuid4(),
        email="otheradmin@test.com",
        full_name="Other Admin",
        role=UserRole.ADMIN,
        password_hash="hashed",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(other_admin)
    await test_db.commit()
    
    other_admin_token = create_access_token({"sub": str(other_admin.id)})
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            f"/activity-templates/{test_template.id}",
            json={"name": "Trying to update"},
            headers={"Authorization": f"Bearer {other_admin_token}"}
        )
        
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_delete_template_success(test_db, test_admin_user, admin_token, override_get_db):
    """Test deleting a template successfully."""
    # Create a new template to delete
    now = datetime.now(timezone.utc)
    template = ActivityTemplate(
        id=uuid4(),
        name="Delete Me Template",
        event_type="Test",
        created_by=test_admin_user.id,
        created_at=now,
        updated_at=now
    )
    test_db.add(template)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.delete(
            f"/activity-templates/{template.id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        
        # Verify template is deleted
        get_response = await client.get(
            f"/activity-templates/{template.id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_delete_template_by_another_admin(test_db, test_template, override_get_db):
    """Test that any admin can delete any template."""
    from app.models.user import User, UserRole
    
    other_admin = User(
        id=uuid4(),
        email="otheradmin2@test.com",
        full_name="Other Admin 2",
        role=UserRole.ADMIN,
        password_hash="hashed",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(other_admin)
    await test_db.commit()
    
    other_admin_token = create_access_token({"sub": str(other_admin.id)})
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.delete(
            f"/activity-templates/{test_template.id}",
            headers={"Authorization": f"Bearer {other_admin_token}"}
        )
        
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_apply_template_success(test_db, test_template, admin_token, override_get_db):
    """Test applying a template to create activities."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activity-templates/{test_template.id}/apply",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["activities_created"] == 3


@pytest.mark.asyncio
async def test_apply_template_creates_independent_activities(test_db, test_template, admin_token, override_get_db):
    """Test that template application creates independent draft activities."""
    from sqlalchemy import select
    from app.models.activity import Activity, ActivityStatus
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Count activities before
        result = await test_db.execute(select(Activity))
        activities_before = len(result.scalars().all())
        
        # Apply template
        response = await client.post(
            f"/activity-templates/{test_template.id}/apply",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 201
        
        # Count activities after
        result = await test_db.execute(select(Activity))
        activities = result.scalars().all()
        activities_after = len(activities)
        
        # Verify 3 new activities were created
        assert activities_after == activities_before + 3
        
        # Verify all new activities are DRAFT status
        new_activities = activities[-3:]
        for activity in new_activities:
            assert activity.status == ActivityStatus.DRAFT


@pytest.mark.asyncio
async def test_apply_template_preserves_existing_activities(test_db, test_template, admin_token, override_get_db):
    """Test that applying template doesn't affect existing activities."""
    from sqlalchemy import select
    from app.models.activity import Activity, ActivityStatus, ActivityPriority
    
    # Create an existing activity
    existing_activity = Activity(
        id=uuid4(),
        title="Existing Activity",
        description="Should not be affected",
        category="Test",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=test_template.created_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(existing_activity)
    await test_db.commit()
    existing_id = existing_activity.id
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Apply template
        response = await client.post(
            f"/activity-templates/{test_template.id}/apply",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 201
        
        # Verify existing activity is unchanged
        result = await test_db.execute(
            select(Activity).where(Activity.id == existing_id)
        )
        existing = result.scalar_one()
        assert existing.title == "Existing Activity"
        assert existing.status == ActivityStatus.PUBLISHED


@pytest.mark.asyncio
async def test_apply_template_not_found(test_db, admin_token, override_get_db):
    """Test applying non-existent template returns 404."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activity-templates/{uuid4()}/apply",
            json={},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_member_cannot_apply_template(test_db, test_template, member_token, override_get_db):
    """Test that members cannot apply templates."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/activity-templates/{test_template.id}/apply",
            json={},
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403
