"""add_activity_schedule_fields

Revision ID: c7d2e5f8a914
Revises: a1b2c3d4e5f6
Create Date: 2026-12-12 10:00:00.000000

The activity form has always asked for a start date, due date, estimated hours
and instructions, but there was nowhere to keep them, so they were discarded.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7d2e5f8a914'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('activities', sa.Column('start_date', sa.Date(), nullable=True))
    op.add_column('activities', sa.Column('due_date', sa.Date(), nullable=True))
    op.add_column('activities', sa.Column('estimated_hours', sa.Float(), nullable=True))
    op.add_column('activities', sa.Column('instructions', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('activities', 'instructions')
    op.drop_column('activities', 'estimated_hours')
    op.drop_column('activities', 'due_date')
    op.drop_column('activities', 'start_date')
