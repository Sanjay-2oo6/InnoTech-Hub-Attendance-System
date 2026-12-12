"""Comprehensive unit tests for template_service.py - Tests all service functions."""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone
from fastapi import HTTPException

from app.services import template_service
from app.models.activity_template import ActivityTemplate, ActivityTemplateItem
from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.schemas.template import TemplateCreate, TemplateUpdate, TemplateItemCreate


# ============================================================================
# CREATE_TEMPLATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_create_template_success():
    """Test: Template created successfully with items."""
    db = AsyncMock()
    admin_id = uuid4()
    
    template_data = TemplateCreate(
        name="Test Template",
        event_type="Workshop",
        items=[
            TemplateItemCreate(
                title="Activity 1",
                description="First activity",
                category="Workshop",
                priority="HIGH",
                display_order=1
            ),
            TemplateItemCreate(
                title="Activity 2",
                description="Second activity",
                category="Workshop",
                priority="MEDIUM",
                display_order=2
            )
        ]
    )
    
    # Mock duplicate check
    result_check = MagicMock()
    result_check.scalar_one_or_none.return_value = None
    
    # Mock template refresh
    template = MagicMock(spec=ActivityTemplate)
    template.id = uuid4()
    template.name = "Test Template"
    template.event_type = "Workshop"
    template.created_by = admin_id
    template.items = []
    
    result_refresh = MagicMock()
    result_refresh.unique().scalar_one.return_value = template
    
    db.execute.side_effect = [result_check, result_refresh]
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    created_template = await template_service.create_template(db, template_data, admin_id)
    
    assert created_template.name == "Test Template"
    assert created_template.event_type == "Workshop"
    db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_create_template_duplicate_name():
    """Test: 409 when template name already exists for event type."""
    db = AsyncMock()
    admin_id = uuid4()
    
    template_data = TemplateCreate(
        name="Existing Template",
        event_type="Workshop",
        items=[
            TemplateItemCreate(
                title="Activity",
                description="Description",
                category="Workshop",
                priority="HIGH",
                display_order=1
            )
        ]
    )
    
    # Mock duplicate found
    existing = MagicMock(spec=ActivityTemplate)
    result = MagicMock()
    result.scalar_one_or_none.return_value = existing
    db.execute.return_value = result
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.create_template(db, template_data, admin_id)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "DUPLICATE_TEMPLATE"


@pytest.mark.asyncio
async def test_create_template_with_single_item():
    """Test: Template created with single item."""
    db = AsyncMock()
    admin_id = uuid4()
    
    template_data = TemplateCreate(
        name="Single Item Template",
        event_type="General",
        items=[
            TemplateItemCreate(
                title="Activity",
                description="Description",
                category="General",
                priority="HIGH",
                display_order=1
            )
        ]
    )
    
    # Mock duplicate check
    result_check = MagicMock()
    result_check.scalar_one_or_none.return_value = None
    
    # Mock template refresh
    template = MagicMock(spec=ActivityTemplate)
    template.id = uuid4()
    template.name = "Single Item Template"
    template.event_type = "General"
    template.items = []
    
    result_refresh = MagicMock()
    result_refresh.unique().scalar_one.return_value = template
    
    db.execute.side_effect = [result_check, result_refresh]
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    created_template = await template_service.create_template(db, template_data, admin_id)
    
    assert created_template.name == "Single Item Template"
    assert created_template.event_type == "General"
    db.commit.assert_called_once()


# ============================================================================
# GET_TEMPLATES Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_templates_all():
    """Test: Retrieve all templates without filters."""
    db = AsyncMock()
    
    template1 = MagicMock(spec=ActivityTemplate)
    template1.id = uuid4()
    template1.name = "Template 1"
    template1.event_type = "Workshop"
    
    template2 = MagicMock(spec=ActivityTemplate)
    template2.id = uuid4()
    template2.name = "Template 2"
    template2.event_type = "Conference"
    
    result = MagicMock()
    result.scalars().all.return_value = [template1, template2]
    db.execute.return_value = result
    
    templates = await template_service.get_templates(db)
    
    assert len(templates) == 2
    assert templates[0].name == "Template 1"
    assert templates[1].name == "Template 2"


@pytest.mark.asyncio
async def test_get_templates_filter_by_event_type():
    """Test: Filter templates by event_type."""
    db = AsyncMock()
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = uuid4()
    template.name = "Workshop Template"
    template.event_type = "Workshop"
    
    result = MagicMock()
    result.scalars().all.return_value = [template]
    db.execute.return_value = result
    
    templates = await template_service.get_templates(db, event_type="Workshop")
    
    assert len(templates) == 1
    assert templates[0].event_type == "Workshop"


@pytest.mark.asyncio
async def test_get_templates_filter_by_admin():
    """Test: Filter templates by creator."""
    db = AsyncMock()
    admin_id = uuid4()
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = uuid4()
    template.name = "My Template"
    template.created_by = admin_id
    
    result = MagicMock()
    result.scalars().all.return_value = [template]
    db.execute.return_value = result
    
    templates = await template_service.get_templates(db, admin_id=admin_id)
    
    assert len(templates) == 1
    assert templates[0].created_by == admin_id


@pytest.mark.asyncio
async def test_get_templates_empty():
    """Test: Return empty list when no templates found."""
    db = AsyncMock()
    
    result = MagicMock()
    result.scalars().all.return_value = []
    db.execute.return_value = result
    
    templates = await template_service.get_templates(db, event_type="NonExistent")
    
    assert templates == []


# ============================================================================
# GET_TEMPLATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_template_success():
    """Test: Retrieve single template with items."""
    db = AsyncMock()
    template_id = uuid4()
    
    item1 = MagicMock(spec=ActivityTemplateItem)
    item1.title = "Item 1"
    item1.priority = "HIGH"
    
    item2 = MagicMock(spec=ActivityTemplateItem)
    item2.title = "Item 2"
    item2.priority = "MEDIUM"
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.name = "Test Template"
    template.event_type = "Workshop"
    template.items = [item1, item2]
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    retrieved = await template_service.get_template(db, template_id)
    
    assert retrieved.id == template_id
    assert len(retrieved.items) == 2


@pytest.mark.asyncio
async def test_get_template_not_found():
    """Test: 404 when template doesn't exist."""
    db = AsyncMock()
    template_id = uuid4()
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = None
    db.execute.return_value = result
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.get_template(db, template_id)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "TEMPLATE_NOT_FOUND"


# ============================================================================
# UPDATE_TEMPLATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_update_template_success():
    """Test: Template updated successfully."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    # Mock get_template
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.name = "Old Name"
    template.event_type = "Workshop"
    template.created_by = admin_id
    template.items = []
    
    result_get = MagicMock()
    result_get.unique().scalar_one_or_none.return_value = template
    
    # Mock duplicate check (should not find duplicate)
    result_dup = MagicMock()
    result_dup.scalar_one_or_none.return_value = None
    
    # Mock refresh - template is updated by the service
    result_refresh = MagicMock()
    result_refresh.unique().scalar_one.return_value = template
    
    db.execute.side_effect = [result_get, result_dup, result_refresh]
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    update_data = TemplateUpdate(name="New Name")
    
    updated = await template_service.update_template(db, template_id, update_data, admin_id)
    
    # Service updates the template object, so name should be updated
    assert template.name == "New Name" or updated.name == "New Name"
    db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_update_template_not_found():
    """Test: 404 when template doesn't exist."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = None
    db.execute.return_value = result
    
    update_data = TemplateUpdate(name="New Name")
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.update_template(db, template_id, update_data, admin_id)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_update_template_by_another_admin():
    """Test: admins share templates, so one can rename another's."""
    db = AsyncMock()
    template = MagicMock(spec=ActivityTemplate)
    template.id = uuid4()
    template.name = "Template"
    template.event_type = "Workshop"
    template.created_by = uuid4()  # Different admin
    
    found = MagicMock()
    found.unique().scalar_one_or_none.return_value = template
    found.unique().scalar_one.return_value = template
    no_duplicate = MagicMock()
    no_duplicate.scalar_one_or_none.return_value = None
    db.execute.side_effect = [found, no_duplicate, found]
    
    result = await template_service.update_template(
        db, template.id, TemplateUpdate(name="New Name"), uuid4()
    )
    
    assert result.name == "New Name"


@pytest.mark.asyncio
async def test_update_template_duplicate_name():
    """Test: 409 when new name already exists for event type."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    # Mock get_template
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.name = "Old Name"
    template.event_type = "Workshop"
    template.created_by = admin_id
    
    result_get = MagicMock()
    result_get.unique().scalar_one_or_none.return_value = template
    
    # Mock duplicate found
    existing = MagicMock(spec=ActivityTemplate)
    result_dup = MagicMock()
    result_dup.scalar_one_or_none.return_value = existing
    
    db.execute.side_effect = [result_get, result_dup]
    
    update_data = TemplateUpdate(name="Existing Name")
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.update_template(db, template_id, update_data, admin_id)
    
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "DUPLICATE_TEMPLATE"


@pytest.mark.asyncio
async def test_update_template_with_items():
    """Test: Update template items successfully."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    # Mock get_template
    old_item = MagicMock(spec=ActivityTemplateItem)
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.name = "Template"
    template.event_type = "Workshop"
    template.created_by = admin_id
    template.items = [old_item]
    
    result_get = MagicMock()
    result_get.unique().scalar_one_or_none.return_value = template
    
    # Mock duplicate check
    result_dup = MagicMock()
    result_dup.scalar_one_or_none.return_value = None
    
    # Mock refresh
    new_item = MagicMock(spec=ActivityTemplateItem)
    template.items = [new_item]
    result_refresh = MagicMock()
    result_refresh.unique().scalar_one.return_value = template
    
    db.execute.side_effect = [result_get, result_dup, result_refresh]
    db.delete = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    update_data = TemplateUpdate(
        items=[
            TemplateItemCreate(
                title="New Item",
                description="Updated",
                category="Workshop",
                priority="HIGH",
                display_order=1
            )
        ]
    )
    
    updated = await template_service.update_template(db, template_id, update_data, admin_id)
    
    db.commit.assert_called_once()


# ============================================================================
# DELETE_TEMPLATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_delete_template_success():
    """Test: Template deleted successfully."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.created_by = admin_id
    
    result = MagicMock()
    result.scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    db.delete = AsyncMock()
    db.commit = AsyncMock()
    
    await template_service.delete_template(db, template_id, admin_id)
    
    db.delete.assert_called_once_with(template)
    db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_delete_template_not_found():
    """Test: 404 when template doesn't exist."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute.return_value = result
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.delete_template(db, template_id, admin_id)
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "TEMPLATE_NOT_FOUND"


@pytest.mark.asyncio
async def test_delete_template_by_another_admin():
    """Test: admins share templates, so one can delete another's."""
    db = AsyncMock()
    template = MagicMock(spec=ActivityTemplate)
    template.created_by = uuid4()  # Different admin
    
    result = MagicMock()
    result.scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    await template_service.delete_template(db, uuid4(), uuid4())
    
    db.delete.assert_awaited_once_with(template)


# ============================================================================
# APPLY_TEMPLATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_apply_template_success():
    """Test: Template applied successfully, activities created."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    # Mock items
    item1 = MagicMock(spec=ActivityTemplateItem)
    item1.title = "Activity 1"
    item1.description = "First"
    item1.category = "Workshop"
    item1.priority = "HIGH"
    
    item2 = MagicMock(spec=ActivityTemplateItem)
    item2.title = "Activity 2"
    item2.description = "Second"
    item2.category = "Workshop"
    item2.priority = "MEDIUM"
    
    # Mock template
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.items = [item1, item2]
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    activities = await template_service.apply_template(db, template_id, admin_id)
    
    assert len(activities) == 2
    assert activities[0].title == "Activity 1"
    assert activities[1].title == "Activity 2"
    assert all(a.status == ActivityStatus.DRAFT for a in activities)
    assert all(a.created_by == admin_id for a in activities)


@pytest.mark.asyncio
async def test_apply_template_not_found():
    """Test: 404 when template doesn't exist."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = None
    db.execute.return_value = result
    
    with pytest.raises(HTTPException) as exc_info:
        await template_service.apply_template(db, template_id, admin_id)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_apply_template_with_event():
    """Test: Apply template with event association."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    event_id = uuid4()
    
    item = MagicMock(spec=ActivityTemplateItem)
    item.title = "Event Activity"
    item.description = "Description"
    item.category = "Event"
    item.priority = "CRITICAL"
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.items = [item]
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    activities = await template_service.apply_template(
        db,
        template_id,
        admin_id,
        event_id=event_id
    )
    
    assert len(activities) == 1
    assert activities[0].title == "Event Activity"
    assert activities[0].priority == ActivityPriority.CRITICAL


@pytest.mark.asyncio
async def test_apply_template_empty():
    """Test: Apply template with no items."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.items = []
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    activities = await template_service.apply_template(db, template_id, admin_id)
    
    assert len(activities) == 0


@pytest.mark.asyncio
async def test_apply_template_priority_mapping():
    """Test: Template items with all priority levels map correctly."""
    db = AsyncMock()
    template_id = uuid4()
    admin_id = uuid4()
    
    items = []
    priorities = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    
    for i, priority in enumerate(priorities):
        item = MagicMock(spec=ActivityTemplateItem)
        item.title = f"Activity {i}"
        item.description = f"Priority {priority}"
        item.category = "Test"
        item.priority = priority
        items.append(item)
    
    template = MagicMock(spec=ActivityTemplate)
    template.id = template_id
    template.items = items
    
    result = MagicMock()
    result.unique().scalar_one_or_none.return_value = template
    db.execute.return_value = result
    
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    
    activities = await template_service.apply_template(db, template_id, admin_id)
    
    assert len(activities) == 4
    priority_map = {
        "LOW": ActivityPriority.LOW,
        "MEDIUM": ActivityPriority.MEDIUM,
        "HIGH": ActivityPriority.HIGH,
        "CRITICAL": ActivityPriority.CRITICAL
    }
    
    for i, priority in enumerate(priorities):
        assert activities[i].priority == priority_map[priority]
