"""create_activity_assignments_table

Revision ID: 180af22f9a68
Revises: 4ab8885c2386
Create Date: 2026-07-31 18:22:17.228106

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '180af22f9a68'
down_revision: Union[str, None] = '4ab8885c2386'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create assignment_status enum if it doesn't exist
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE assignment_status AS ENUM (
                'ASSIGNED',
                'IN_PROGRESS',
                'UNDER_REVIEW',
                'VERIFIED'
            );
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Create activity_assignments table
    op.create_table(
        'activity_assignments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('activity_id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('status', postgresql.ENUM('ASSIGNED', 'IN_PROGRESS', 'UNDER_REVIEW', 'VERIFIED', name='assignment_status', create_type=False), nullable=False, server_default='ASSIGNED'),
        sa.Column('assigned_by', sa.UUID(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['activity_id'], ['activities.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['assigned_by'], ['users.id']),
        sa.UniqueConstraint('activity_id', 'user_id', name='uq_activity_assignment')
    )
    
    # Create indexes
    op.create_index('idx_activity_assignments_activity', 'activity_assignments', ['activity_id'])
    op.create_index('idx_activity_assignments_user', 'activity_assignments', ['user_id'])
    op.create_index('idx_activity_assignments_status', 'activity_assignments', ['status'])
    op.create_index('idx_activity_assignments_created_at', 'activity_assignments', ['created_at'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_activity_assignments_created_at', 'activity_assignments')
    op.drop_index('idx_activity_assignments_status', 'activity_assignments')
    op.drop_index('idx_activity_assignments_user', 'activity_assignments')
    op.drop_index('idx_activity_assignments_activity', 'activity_assignments')
    
    # Drop table
    op.drop_table('activity_assignments')
    
    # Drop enum
    op.execute('DROP TYPE assignment_status')
