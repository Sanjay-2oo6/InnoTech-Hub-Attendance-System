"""create_activity_progress_and_evidence_tables

Revision ID: 836ca49eaad1
Revises: 180af22f9a68
Create Date: 2026-08-05 23:06:58.884677

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '836ca49eaad1'
down_revision: Union[str, None] = '180af22f9a68'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create evidence_type enum first without check
    op.execute("CREATE TYPE evidence_type AS ENUM ('PHOTO', 'VIDEO')")
    
    # Create activity_progress_updates table
    op.create_table(
        'activity_progress_updates',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('assignment_id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['assignment_id'], ['activity_assignments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for activity_progress_updates
    op.create_index('idx_progress_assignment', 'activity_progress_updates', ['assignment_id'])
    op.create_index('idx_progress_created_at', 'activity_progress_updates', ['created_at'])
    
    # Create activity_evidence table
    op.create_table(
        'activity_evidence',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('progress_update_id', sa.UUID(), nullable=False),
        sa.Column('evidence_type', postgresql.ENUM('PHOTO', 'VIDEO', name='evidence_type', create_type=False), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.Column('captured_latitude', sa.Float(), nullable=True),
        sa.Column('captured_longitude', sa.Float(), nullable=True),
        sa.Column('device_information', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.CheckConstraint('duration_seconds IS NULL OR duration_seconds > 0', name='check_duration_positive'),
        sa.ForeignKeyConstraint(['progress_update_id'], ['activity_progress_updates.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for activity_evidence
    op.create_index('idx_activity_evidence_progress', 'activity_evidence', ['progress_update_id'])
    op.create_index('idx_activity_evidence_type', 'activity_evidence', ['evidence_type'])
    op.create_index('idx_activity_evidence_created_at', 'activity_evidence', ['created_at'])


def downgrade() -> None:
    # Drop indexes for activity_evidence
    op.drop_index('idx_activity_evidence_created_at', table_name='activity_evidence')
    op.drop_index('idx_activity_evidence_type', table_name='activity_evidence')
    op.drop_index('idx_activity_evidence_progress', table_name='activity_evidence')
    
    # Drop activity_evidence table
    op.drop_table('activity_evidence')
    
    # Drop indexes for activity_progress_updates
    op.drop_index('idx_progress_created_at', table_name='activity_progress_updates')
    op.drop_index('idx_progress_assignment', table_name='activity_progress_updates')
    
    # Drop activity_progress_updates table
    op.drop_table('activity_progress_updates')
    
    # Drop evidence_type enum
    op.execute("DROP TYPE evidence_type")
