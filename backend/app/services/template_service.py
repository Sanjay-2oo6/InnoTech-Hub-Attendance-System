"""Activity Template Service."""

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import joinedload
from fastapi import HTTPException, status

from app.models.activity_template import ActivityTemplate, ActivityTemplateItem
from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.schemas.template import TemplateCreate, TemplateUpdate


async def create_template(
    db: AsyncSession,
    data: TemplateCreate,
    admin_id: UUID
) -> ActivityTemplate:
    """
    Create a new activity template.
    
    Args:
        db: Database session
        data: Template data
        admin_id: Administrator creating the template
        
    Returns:
        Created template with items
        
    Raises:
        HTTPException 409: Template name already exists for this event type
    """
    # Check for duplicate template name within event type
    result = await db.execute(
        select(ActivityTemplate)
        .where(
            and_(
                ActivityTemplate.event_type == data.event_type,
                ActivityTemplate.name == data.name
            )
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "DUPLICATE_TEMPLATE",
                "message": f"Template '{data.name}' already exists for event type '{data.event_type}'"
            }
        )
    
    # Create template
    now = datetime.now(timezone.utc)
    template = ActivityTemplate(
        name=data.name,
        event_type=data.event_type,
        created_by=admin_id,
        created_at=now,
        updated_at=now
    )
    db.add(template)
    await db.flush()
    
    # Create template items
    for item_data in data.items:
        item = ActivityTemplateItem(
            template_id=template.id,
            title=item_data.title,
            description=item_data.description,
            category=item_data.category,
            priority=item_data.priority,
            display_order=item_data.display_order,
            created_at=now
        )
        db.add(item)
    
    await db.commit()
    await db.refresh(template)
    
    # Load items relationship
    result = await db.execute(
        select(ActivityTemplate)
        .where(ActivityTemplate.id == template.id)
        .options(joinedload(ActivityTemplate.items))
    )
    template = result.unique().scalar_one()
    
    return template


async def get_templates(
    db: AsyncSession,
    event_type: Optional[str] = None,
    admin_id: Optional[UUID] = None
) -> List[ActivityTemplate]:
    """
    Get all templates with optional filters.
    
    Args:
        db: Database session
        event_type: Filter by event type
        admin_id: Filter by creator
        
    Returns:
        List of templates
    """
    query = select(ActivityTemplate)
    
    if event_type:
        query = query.where(ActivityTemplate.event_type == event_type)
    
    if admin_id:
        query = query.where(ActivityTemplate.created_by == admin_id)
    
    query = query.order_by(ActivityTemplate.event_type, ActivityTemplate.name)
    
    result = await db.execute(query)
    templates = result.scalars().all()
    
    return templates


async def get_template(
    db: AsyncSession,
    template_id: UUID
) -> ActivityTemplate:
    """
    Get a template by ID with its items.
    
    Args:
        db: Database session
        template_id: Template ID
        
    Returns:
        Template with items
        
    Raises:
        HTTPException 404: Template not found
    """
    result = await db.execute(
        select(ActivityTemplate)
        .where(ActivityTemplate.id == template_id)
        .options(joinedload(ActivityTemplate.items))
    )
    template = result.unique().scalar_one_or_none()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TEMPLATE_NOT_FOUND", "message": "Template not found"}
        )
    
    return template


async def update_template(
    db: AsyncSession,
    template_id: UUID,
    data: TemplateUpdate,
    admin_id: UUID
) -> ActivityTemplate:
    """
    Update a template.
    
    Args:
        db: Database session
        template_id: Template ID
        data: Update data
        admin_id: Administrator updating the template
        
    Returns:
        Updated template
        
    Raises:
        HTTPException 404: Template not found
        HTTPException 409: Duplicate name
    """
    # Fetch template
    template = await get_template(db, template_id)
    
    # Check for duplicate name if changing name or event_type
    if data.name or data.event_type:
        new_name = data.name if data.name else template.name
        new_event_type = data.event_type if data.event_type else template.event_type
        
        if new_name != template.name or new_event_type != template.event_type:
            result = await db.execute(
                select(ActivityTemplate)
                .where(
                    and_(
                        ActivityTemplate.event_type == new_event_type,
                        ActivityTemplate.name == new_name,
                        ActivityTemplate.id != template_id
                    )
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "DUPLICATE_TEMPLATE",
                        "message": f"Template '{new_name}' already exists for event type '{new_event_type}'"
                    }
                )
    
    # Update fields
    if data.name:
        template.name = data.name
    if data.event_type:
        template.event_type = data.event_type
    
    template.updated_at = datetime.now(timezone.utc)
    
    # Update items if provided
    if data.items is not None:
        # Delete existing items
        for item in template.items:
            await db.delete(item)
        await db.flush()
        
        # Create new items
        now = datetime.now(timezone.utc)
        for item_data in data.items:
            item = ActivityTemplateItem(
                template_id=template.id,
                title=item_data.title,
                description=item_data.description,
                category=item_data.category,
                priority=item_data.priority,
                display_order=item_data.display_order,
                created_at=now
            )
            db.add(item)
    
    await db.commit()
    await db.refresh(template)
    
    # Reload with items
    result = await db.execute(
        select(ActivityTemplate)
        .where(ActivityTemplate.id == template.id)
        .options(joinedload(ActivityTemplate.items))
    )
    template = result.unique().scalar_one()
    
    return template


async def delete_template(
    db: AsyncSession,
    template_id: UUID,
    admin_id: UUID
) -> None:
    """
    Delete a template.
    
    Args:
        db: Database session
        template_id: Template ID
        admin_id: Administrator deleting the template
        
    Raises:
        HTTPException 404: Template not found
    """
    # Fetch template
    result = await db.execute(
        select(ActivityTemplate)
        .where(ActivityTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TEMPLATE_NOT_FOUND", "message": "Template not found"}
        )
    
    await db.delete(template)
    await db.commit()


async def apply_template(
    db: AsyncSession,
    template_id: UUID,
    admin_id: UUID,
    event_id: Optional[UUID] = None
) -> List[Activity]:
    """
    Apply a template to generate draft activities.
    
    Args:
        db: Database session
        template_id: Template ID
        admin_id: Administrator applying the template
        event_id: Optional event association
        
    Returns:
        List of created activities
        
    Raises:
        HTTPException 404: Template not found
    """
    # Fetch template with items
    template = await get_template(db, template_id)
    
    # Create activities from template items
    now = datetime.now(timezone.utc)
    activities = []
    
    for item in template.items:
        # Map priority string to enum
        priority_map = {
            "LOW": ActivityPriority.LOW,
            "MEDIUM": ActivityPriority.MEDIUM,
            "HIGH": ActivityPriority.HIGH,
            "CRITICAL": ActivityPriority.CRITICAL
        }
        
        activity = Activity(
            title=item.title,
            description=item.description,
            category=item.category,
            priority=priority_map.get(item.priority, ActivityPriority.MEDIUM),
            status=ActivityStatus.DRAFT,
            created_by=admin_id,
            created_at=now,
            updated_at=now
        )
        
        db.add(activity)
        activities.append(activity)
    
    await db.commit()
    
    # Refresh all activities
    for activity in activities:
        await db.refresh(activity)
    
    return activities
