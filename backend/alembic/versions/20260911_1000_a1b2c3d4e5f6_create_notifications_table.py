"""create_notifications_table

Revision ID: a1b2c3d4e5f6
Revises: 20260908_1300_add_auth_security
Create Date: 2026-09-11 10:00:00.000000

Phase 2: Create the notifications table per the documented database schema.
Implements persistent notification read/unread state with nullable read_at timestamp.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'au20260908130'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create notification_status enum type
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE notification_status AS ENUM ('UNREAD', 'READ');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Create notification_type enum type (may already exist, so use IF NOT EXISTS via execute)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE notification_type AS ENUM (
                'CHECK_IN',
                'CHECK_OUT',
                'LEFT_BOUNDARY',
                'RETURNED',
                'EMERGENCY_CREATED',
                'EMERGENCY_APPROVED',
                'EMERGENCY_REJECTED',
                'EMERGENCY_CANCELLED',
                'BLOCK_APPLIED',
                'BLOCK_REMOVED',
                'ACTIVITY_ASSIGNED',
                'ACTIVITY_COMPLETED',
                'SYSTEM',
                'ADMIN'
            );
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Create notifications table per schema documentation
    op.create_table(
        'notifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('attendance_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('type', postgresql.ENUM(
            'CHECK_IN', 'CHECK_OUT', 'LEFT_BOUNDARY', 'RETURNED',
            'EMERGENCY_CREATED', 'EMERGENCY_APPROVED', 'EMERGENCY_REJECTED', 'EMERGENCY_CANCELLED',
            'BLOCK_APPLIED', 'BLOCK_REMOVED', 'ACTIVITY_ASSIGNED', 'ACTIVITY_COMPLETED',
            'SYSTEM', 'ADMIN',
            name='notification_type',
            create_type=False
        ), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('status', postgresql.ENUM('UNREAD', 'READ', name='notification_status', create_type=False), 
                  nullable=False, server_default='UNREAD'),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['attendance_id'], ['attendance_records.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['event_id'], ['sessions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes per schema documentation
    op.create_index('ix_notifications_user', 'notifications', ['user_id'], unique=False)
    op.create_index('ix_notifications_status', 'notifications', ['status'], unique=False)
    op.create_index('ix_notifications_type', 'notifications', ['type'], unique=False)
    op.create_index('ix_notifications_created_at', 'notifications', ['created_at'], unique=False)


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_notifications_created_at', table_name='notifications')
    op.drop_index('ix_notifications_type', table_name='notifications')
    op.drop_index('ix_notifications_status', table_name='notifications')
    op.drop_index('ix_notifications_user', table_name='notifications')
    
    # Drop notifications table
    op.drop_table('notifications')
    
    # Drop enums
    op.execute('DROP TYPE notification_type')
    op.execute('DROP TYPE notification_status')
