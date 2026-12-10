"""add_authentication_security_fields

Revision ID: 20260908_1300_add_auth_security
Revises: 20260908_1200_create_backup_metadata
Create Date: 2026-09-08 13:00:00.000000

M24 Authentication Security: Add rate limiting, account locking, and JWT revocation fields
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '20260908_1300_add_auth_security'
down_revision: Union[str, None] = '20260908_1200_create_backup_metadata'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add authentication security fields to users table
    op.add_column('users', sa.Column('failed_login_attempts', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('users', sa.Column('account_locked_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('jwt_revoked_at', sa.DateTime(timezone=True), nullable=True))
    
    # Create indexes for performance
    op.create_index('ix_users_account_locked_until', 'users', ['account_locked_until'])
    op.create_index('ix_users_jwt_revoked_at', 'users', ['jwt_revoked_at'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_users_jwt_revoked_at', table_name='users')
    op.drop_index('ix_users_account_locked_until', table_name='users')
    
    # Remove columns
    op.drop_column('users', 'jwt_revoked_at')
    op.drop_column('users', 'account_locked_until')
    op.drop_column('users', 'failed_login_attempts')
