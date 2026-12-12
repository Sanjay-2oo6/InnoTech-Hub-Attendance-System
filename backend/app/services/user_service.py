"""User management: administrators create and edit members; users change their own password."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.activity_history import ActivityHistory, ActivityType, HistoryCategory
from app.models.user import User, UserRole
from app.schemas.user import MemberCreate, MemberUpdate


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _email_in_use() -> HTTPException:
    return _error(
        status.HTTP_409_CONFLICT, "EMAIL_ALREADY_EXISTS", "An account with this email already exists."
    )


async def _ensure_email_free(email: str, db: AsyncSession, ignore: Optional[UUID] = None) -> None:
    query = select(User.id).where(func.lower(User.email) == email)
    if ignore:
        query = query.where(User.id != ignore)
    if (await db.execute(query.limit(1))).first():
        raise _email_in_use()


def _set_password(user: User, password: str) -> None:
    """Store the new password, lift any lock, and reject tokens issued before now."""
    user.password_hash = hash_password(password)
    user.failed_login_attempts = 0
    user.account_locked_until = None
    # Token issue times are whole seconds; match that so a sign-in within the
    # same second as the change is not rejected as already revoked.
    user.jwt_revoked_at = datetime.now(timezone.utc).replace(microsecond=0)


def _audit(db: AsyncSession, user: User, actor_id: UUID, title: str, description: str, **values) -> None:
    """Queue an audit record in the caller's transaction. Never pass passwords in values."""
    db.add(ActivityHistory(
        user_id=user.id, actor_id=actor_id, category=HistoryCategory.ADMIN,
        activity_type=ActivityType.PROFILE_UPDATED, title=title, description=description,
        retention_days=365, **values,
    ))


async def _commit(db: AsyncSession) -> None:
    """Commit, reporting a concurrent duplicate email as a conflict rather than a 500."""
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise _email_in_use()


async def list_users(db: AsyncSession) -> list[User]:
    result = await db.execute(select(User).order_by(func.lower(User.full_name)))
    return list(result.scalars().all())


async def create_member(data: MemberCreate, admin_id: UUID, db: AsyncSession) -> User:
    email = data.email.lower()
    await _ensure_email_free(email, db)
    user = User(
        full_name=data.full_name, email=email,
        password_hash=hash_password(data.password), role=UserRole.MEMBER,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise _email_in_use()
    _audit(
        db, user, admin_id, "Account Created", f"Administrator created an account for {user.full_name}",
        new_values={"full_name": user.full_name, "email": user.email, "role": user.role.value},
    )
    await _commit(db)
    await db.refresh(user)
    return user


async def update_member(user_id: UUID, data: MemberUpdate, admin_id: UUID, db: AsyncSession) -> User:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise _error(status.HTTP_404_NOT_FOUND, "USER_NOT_FOUND", "User not found.")
    if user.role != UserRole.MEMBER:
        raise _error(
            status.HTTP_403_FORBIDDEN, "NOT_A_MEMBER", "Only member accounts can be edited here."
        )

    before = {"full_name": user.full_name, "email": user.email}
    if data.email is not None:
        email = data.email.lower()
        await _ensure_email_free(email, db, ignore=user.id)
        user.email = email
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.password is not None:
        _set_password(user, data.password)

    _audit(
        db, user, admin_id, "Account Updated", f"Administrator updated the account of {user.full_name}",
        previous_values=before, new_values={"full_name": user.full_name, "email": user.email},
        extra_data={"password_reset": data.password is not None},
    )
    await _commit(db)
    await db.refresh(user)
    return user


async def change_own_password(user: User, current: str, new: str, db: AsyncSession) -> None:
    # 400, not 401: the session is valid, and clients sign the user out on 401.
    if not verify_password(current, user.password_hash):
        raise _error(
            status.HTTP_400_BAD_REQUEST, "INVALID_CURRENT_PASSWORD", "Your current password is incorrect."
        )
    if current == new:
        raise _error(
            status.HTTP_400_BAD_REQUEST, "PASSWORD_UNCHANGED", "Choose a password you are not already using."
        )
    _set_password(user, new)
    _audit(db, user, user.id, "Password Changed", f"{user.full_name} changed their password")
    await db.commit()
