"""create activity_history table

Revision ID: activity_history_001
Revises: 3f8e9d5c7b2a
Create Date: 2026-08-13 14:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'activity_history_001'
down_revision = '3f8e9d5c7b2a'  # Depends on emergency_tickets migration
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'activity_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('attendance_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('category', postgresql.ENUM(
            'ATTENDANCE', 'PRESENCE', 'ACTIVITY', 'EMERGENCY', 'BLOCK',
            'NOTIFICATION', 'ADMIN', 'SYSTEM',
            name='historycategory',
            create_type=True
        ), nullable=False),
        sa.Column('activity_type', postgresql.ENUM(
            'CHECK_IN', 'CHECK_OUT', 'PRESENCE_OK', 'LEFT', 'RETURNED',
            'ACTIVITY_ASSIGNED', 'ACTIVITY_UPDATED', 'ACTIVITY_COMPLETED',
            'EMERGENCY_CREATED', 'EMERGENCY_APPROVED', 'EMERGENCY_REJECTED',
            'EMERGENCY_CANCELLED', 'BLOCK_APPLIED', 'BLOCK_REMOVED',
            'NOTIFICATION_SENT', 'PROFILE_UPDATED', 'SESSION_JOINED',
            'SESSION_COMPLETED',
            name='activitytype',
            create_type=True
        ), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('extra_data', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['attendance_id'], ['attendance_records.id'], ),
        sa.ForeignKeyConstraint(['event_id'], ['sessions.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_activity_history_user_id'), 'activity_history', ['user_id'], unique=False)
    op.create_index(op.f('ix_activity_history_event_id'), 'activity_history', ['event_id'], unique=False)
    op.create_index(op.f('ix_activity_history_category'), 'activity_history', ['category'], unique=False)
    op.create_index(op.f('ix_activity_history_activity_type'), 'activity_history', ['activity_type'], unique=False)
    op.create_index(op.f('ix_activity_history_created_at'), 'activity_history', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_activity_history_created_at'), table_name='activity_history')
    op.drop_index(op.f('ix_activity_history_activity_type'), table_name='activity_history')
    op.drop_index(op.f('ix_activity_history_category'), table_name='activity_history')
    op.drop_index(op.f('ix_activity_history_event_id'), table_name='activity_history')
    op.drop_index(op.f('ix_activity_history_user_id'), table_name='activity_history')
    op.drop_table('activity_history')
    op.execute('DROP TYPE activitytype')
    op.execute('DROP TYPE historycategory')
