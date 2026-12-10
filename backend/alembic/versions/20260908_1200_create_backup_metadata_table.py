"""create_backup_metadata_table

Revision ID: 20260908_1200
Revises: 10d8b194c724
Create Date: 2026-09-08 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '20260908_1200_create_backup_metadata'
down_revision: Union[str, None] = '10d8b194c724'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create backup_metadata table
    op.create_table(
        'backup_metadata',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('backup_reference', sa.String(length=255), nullable=False),
        sa.Column('backup_type', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('backup_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('verified', sa.Boolean(), nullable=False),
        sa.Column('verification_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('verification_details', sa.Text(), nullable=True),
        sa.Column('failure_reason', sa.Text(), nullable=True),
        sa.Column('initiated_by', sa.UUID(), nullable=True),
        sa.Column('initiated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['initiated_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes (matching M23 requirements)
    op.create_index('ix_backup_metadata_backup_reference', 'backup_metadata', ['backup_reference'], unique=True)
    op.create_index('ix_backup_metadata_status', 'backup_metadata', ['status'])
    op.create_index('ix_backup_metadata_verified', 'backup_metadata', ['verified'])
    op.create_index('ix_backup_metadata_initiated_at', 'backup_metadata', ['initiated_at'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_backup_metadata_initiated_at', table_name='backup_metadata')
    op.drop_index('ix_backup_metadata_verified', table_name='backup_metadata')
    op.drop_index('ix_backup_metadata_status', table_name='backup_metadata')
    op.drop_index('ix_backup_metadata_backup_reference', table_name='backup_metadata')
    
    # Drop table
    op.drop_table('backup_metadata')
