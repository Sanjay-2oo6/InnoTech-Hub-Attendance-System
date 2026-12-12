"""Schemas for administrator user management and self-service password change."""

from datetime import datetime
from typing import Annotated, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models.user import UserRole

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class UserListItem(BaseModel):
    """Account as shown to administrators. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    role: UserRole
    created_at: datetime


class MemberCreate(BaseModel):
    """New member account. The role is always member, so it is not accepted here."""

    full_name: FullName
    email: EmailStr
    password: Password


class MemberUpdate(BaseModel):
    """Partial update of a member. Setting a password signs the member out everywhere."""

    full_name: Optional[FullName] = None
    email: Optional[EmailStr] = None
    password: Optional[Password] = None


class ChangePasswordRequest(BaseModel):
    """Change of the signed-in user's own password."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password
