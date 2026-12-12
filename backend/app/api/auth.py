"""Authentication API routes with M24 security enhancements."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.schemas.auth import LoginRequest, TokenResponse, UserRead
from app.schemas.user import ChangePasswordRequest
from app.services import auth_service, user_service

router = APIRouter()
me_router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return JWT token (M24: with rate limiting and account locking)."""
    result = await auth_service.login(data.email, data.password, db)
    return result


@me_router.get("/me", response_model=UserRead)
async def get_me(current_user = Depends(get_current_user)):
    """Get current user profile."""
    return current_user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: ChangePasswordRequest,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Change the signed-in user's password and sign them out on every device."""
    await user_service.change_own_password(current_user, data.current_password, data.new_password, db)


# M24 Admin Security Endpoints

class UnlockAccountRequest(BaseModel):
    """Request to unlock a user account."""
    user_id: UUID


class RevokeSessionsRequest(BaseModel):
    """Request to revoke all JWT tokens for a user."""
    user_id: UUID


@router.post("/admin/unlock-account", response_model=UserRead)
async def unlock_account(
    data: UnlockAccountRequest,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Unlock a locked user account (Administrator only).
    
    M24: Allows administrators to manually unlock accounts that have been
    temporarily locked due to excessive failed login attempts.
    """
    user = await auth_service.unlock_account(data.user_id, current_user.id, db)
    return user


@router.post("/admin/revoke-sessions", response_model=UserRead)
async def revoke_user_sessions(
    data: RevokeSessionsRequest,
    current_user = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Revoke all active JWT tokens for a user (Administrator only).
    
    M24: Forces user to re-authenticate by marking all existing tokens as invalid.
    Useful for security incidents or when credentials may have been compromised.
    """
    user = await auth_service.revoke_user_jwt(data.user_id, current_user.id, db)
    return user


@router.post("/revoke-my-sessions", response_model=UserRead)
async def revoke_my_sessions(
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Revoke all active JWT tokens for the current user (Self-service).
    
    M24: Allows users to log out of all sessions/devices if they suspect
    unauthorized access. Current token will also become invalid.
    """
    user = await auth_service.revoke_user_jwt(current_user.id, None, db)
    return user
