"""Authentication service with M21 audit logging and M24 security enhancements."""

from datetime import timedelta, datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select, update
from fastapi import HTTPException, status

from app.models.user import User
from app.core.security import verify_password, create_access_token
from app.core.config import settings


async def _check_account_lock(user: User) -> None:
    """Check if account is currently locked."""
    if user.account_locked_until:
        # Check if lock has expired
        now = datetime.now(timezone.utc)
        # Ensure account_locked_until is offset-aware
        locked_until = user.account_locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        
        if locked_until > now:
            # Account is still locked
            remaining_minutes = int((locked_until - now).total_seconds() / 60)
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail={
                    "code": "ACCOUNT_LOCKED",
                    "message": f"Account is temporarily locked. Try again in {remaining_minutes} minutes.",
                    "locked_until": locked_until.isoformat()
                }
            )


async def _handle_failed_login(db: AsyncSession, user: User, email: str) -> None:
    """Handle failed login attempt with rate limiting and M21 audit."""
    # Increment failed attempts
    user.failed_login_attempts += 1
    
    # Check if we should lock the account
    if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
        lock_duration = timedelta(minutes=settings.ACCOUNT_LOCK_DURATION_MINUTES)
        user.account_locked_until = datetime.now(timezone.utc) + lock_duration
        user.failed_login_attempts = 0  # Reset counter after locking
        
        # M21: Audit account lock event
        from app.services.audit_log_service import record_event
        from app.models.activity_history import HistoryCategory, ActivityType
        
        try:
            await record_event(
                db=db,
                user_id=user.id,
                category=HistoryCategory.ADMIN,
                activity_type=ActivityType.PROFILE_UPDATED,
                title="Account Locked",
                description=f"Account {user.full_name} locked due to excessive failed login attempts",
                extra_data={
                    "email": email,
                    "reason": "max_failed_attempts",
                    "locked_until": user.account_locked_until.isoformat(),
                    "max_attempts": settings.MAX_FAILED_LOGIN_ATTEMPTS
                },
                retention_days=365
            )
        except Exception:
            pass
    
    await db.commit()
    
    # M21: Audit failed login attempt
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=user.id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.PROFILE_UPDATED,
            title="Failed Login Attempt",
            description=f"Failed password verification for user {user.full_name}",
            extra_data={
                "email": email,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "result": "failed",
                "reason": "invalid_password",
                "failed_attempts": user.failed_login_attempts
            },
            retention_days=90
        )
    except Exception:
        pass
    
    # Determine error message
    remaining_attempts = settings.MAX_FAILED_LOGIN_ATTEMPTS - user.failed_login_attempts
    if remaining_attempts > 0:
        message = f"Incorrect email or password. {remaining_attempts} attempts remaining."
    else:
        message = f"Account locked for {settings.ACCOUNT_LOCK_DURATION_MINUTES} minutes due to excessive failed login attempts."
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "code": "INVALID_CREDENTIALS",
            "message": message
        }
    )


async def _handle_successful_login(db: AsyncSession, user: User) -> None:
    """Reset failed attempts and update last login time on successful authentication."""
    # Reset failed attempts counter
    if user.failed_login_attempts > 0:
        user.failed_login_attempts = 0
        await db.commit()


async def authenticate_user(email: str, password: str, db: AsyncSession) -> User:
    """
    Authenticate user with email and password.
    
    Args:
        email: User email
        password: Plain password
        db: Database session
        
    Returns:
        User object if authenticated
        
    Raises:
        HTTPException: If authentication fails (invalid credentials or account locked)
    """
    # Get user by email
    result = await db.execute(select(User).where(func.lower(User.email) == email.lower()))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_CREDENTIALS",
                "message": "Incorrect email or password."
            }
        )
    
    # M24: Check if account is locked
    await _check_account_lock(user)
    
    # Verify password
    if not verify_password(password, user.password_hash):
        await _handle_failed_login(db, user, email)
        return  # Never reached, _handle_failed_login raises
    
    # M24: Reset failed attempts on successful authentication
    await _handle_successful_login(db, user)
    
    return user


async def login(email: str, password: str, db: AsyncSession) -> dict:
    """
    Login user and create JWT token with M21 audit logging and M24 security.
    
    Args:
        email: User email
        password: Plain password
        db: Database session
        
    Returns:
        Dict with access_token, token_type, expires_in_minutes, user
        
    Raises:
        HTTPException: If authentication fails
    """
    # Get user by email
    result = await db.execute(select(User).where(func.lower(User.email) == email.lower()))
    user = result.scalar_one_or_none()
    
    if not user:
        # M21: Audit failed login attempt (unknown email)
        from app.services.audit_log_service import record_event
        from app.models.activity_history import HistoryCategory, ActivityType
        
        try:
            await record_event(
                db=db,
                user_id=None,
                category=HistoryCategory.ADMIN,
                activity_type=ActivityType.PROFILE_UPDATED,
                title="Failed Login Attempt",
                description=f"Failed login attempt for unknown email: {email}",
                extra_data={
                    "email": email,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "result": "failed",
                    "reason": "unknown_email"
                },
                retention_days=90
            )
        except Exception:
            pass
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_CREDENTIALS",
                "message": "Incorrect email or password."
            }
        )
    
    # M24: Check if account is locked
    await _check_account_lock(user)
    
    # Verify password
    if not verify_password(password, user.password_hash):
        await _handle_failed_login(db, user, email)
        return  # Never reached
    
    # M24: Reset failed attempts on successful login
    await _handle_successful_login(db, user)
    
    # M24: Include token issued time in JWT for revocation checking
    now = datetime.now(timezone.utc)
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "iat": int(now.timestamp())  # Issued at timestamp for revocation checking
        },
        expires_delta=timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)
    )
    
    # M21: Audit successful login
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=user.id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.SESSION_JOINED,
            title="Successful Login",
            description=f"User {user.full_name} logged in successfully",
            extra_data={
                "email": email,
                "timestamp": now.isoformat(),
                "result": "success",
                "role": user.role.value
            },
            retention_days=365
        )
    except Exception:
        pass
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_minutes": settings.JWT_EXPIRATION_MINUTES,
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role.value
        }
    }


async def unlock_account(user_id: UUID, admin_id: UUID, db: AsyncSession) -> User:
    """
    Unlock a user account (administrator only).
    
    Args:
        user_id: ID of user to unlock
        admin_id: ID of administrator performing the action
        db: Database session
        
    Returns:
        Updated user object
        
    Raises:
        HTTPException: If user not found
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "USER_NOT_FOUND",
                "message": "User not found."
            }
        )
    
    # Reset lock and failed attempts
    user.account_locked_until = None
    user.failed_login_attempts = 0
    await db.commit()
    await db.refresh(user)
    
    # M21: Audit unlock event
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        await record_event(
            db=db,
            user_id=admin_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.PROFILE_UPDATED,
            title="Account Unlocked",
            description=f"Administrator unlocked account for {user.full_name}",
            extra_data={
                "target_user_id": str(user_id),
                "target_email": user.email,
                "unlocked_by": str(admin_id),
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            retention_days=365
        )
    except Exception:
        pass
    
    return user


async def revoke_user_jwt(user_id: UUID, admin_id: Optional[UUID], db: AsyncSession) -> User:
    """
    Revoke all JWT tokens for a user.
    
    Sets jwt_revoked_at timestamp. All tokens issued before this time will be rejected.
    
    Args:
        user_id: ID of user whose tokens should be revoked
        admin_id: ID of administrator (if admin-initiated), or None (if self-initiated)
        db: Database session
        
    Returns:
        Updated user object
        
    Raises:
        HTTPException: If user not found
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "USER_NOT_FOUND",
                "message": "User not found."
            }
        )
    
    # Set revocation timestamp
    now = datetime.now(timezone.utc)
    user.jwt_revoked_at = now
    await db.commit()
    await db.refresh(user)
    
    # M21: Audit revocation event
    from app.services.audit_log_service import record_event
    from app.models.activity_history import HistoryCategory, ActivityType
    
    try:
        initiator = "administrator" if admin_id and admin_id != user_id else "user"
        await record_event(
            db=db,
            user_id=admin_id or user_id,
            category=HistoryCategory.ADMIN,
            activity_type=ActivityType.SESSION_JOINED,
            title="JWT Tokens Revoked",
            description=f"All JWT tokens revoked for {user.full_name} by {initiator}",
            extra_data={
                "target_user_id": str(user_id),
                "target_email": user.email,
                "revoked_by": str(admin_id) if admin_id else str(user_id),
                "initiator": initiator,
                "revoked_at": now.isoformat()
            },
            retention_days=365
        )
    except Exception:
        pass
    
    return user
