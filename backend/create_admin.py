"""Create the first administrator from environment variables.

Used once to bootstrap a deployed database, where seed_db.py's well-known
demo passwords must never be used. start.sh runs this when both variables
below are set; it does nothing if the account already exists.

    BOOTSTRAP_ADMIN_EMAIL      admin login email
    BOOTSTRAP_ADMIN_PASSWORD   at least 12 characters, chosen by the operator
    BOOTSTRAP_ADMIN_NAME       optional display name (default "Administrator")

Remove BOOTSTRAP_ADMIN_PASSWORD from the environment once the admin exists.
"""

import asyncio
import os
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole

MIN_PASSWORD_LENGTH = 12


async def create_admin() -> int:
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    name = os.getenv("BOOTSTRAP_ADMIN_NAME", "").strip() or "Administrator"

    if not email or not password:
        print("[create_admin] BOOTSTRAP_ADMIN_EMAIL/PASSWORD not set; skipping")
        return 0
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"[create_admin] password shorter than {MIN_PASSWORD_LENGTH} characters; refusing")
        return 1

    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            print(f"[create_admin] {email} already exists; nothing to do")
            return 0

        db.add(
            User(
                email=email,
                password_hash=hash_password(password),
                full_name=name,
                role=UserRole.ADMIN,
            )
        )
        await db.commit()
        print(f"[create_admin] created admin {email}")
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(create_admin()))
