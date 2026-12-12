"""User management API routes (administrators only)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_admin
from app.schemas.user import MemberCreate, MemberUpdate, UserListItem
from app.services import user_service

router = APIRouter()


@router.get("", response_model=list[UserListItem])
async def list_users(_admin=Depends(require_admin), db: AsyncSession = Depends(get_db)):
    """List every account, ordered by name."""
    return await user_service.list_users(db)


@router.post("", response_model=UserListItem, status_code=status.HTTP_201_CREATED)
async def create_member(
    data: MemberCreate, admin=Depends(require_admin), db: AsyncSession = Depends(get_db)
):
    """Create a member account with a temporary password."""
    return await user_service.create_member(data, admin.id, db)


@router.patch("/{user_id}", response_model=UserListItem)
async def update_member(
    user_id: UUID, data: MemberUpdate, admin=Depends(require_admin), db: AsyncSession = Depends(get_db)
):
    """Change a member's name, email or password."""
    return await user_service.update_member(user_id, data, admin.id, db)
