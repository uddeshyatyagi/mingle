"""add structured generation fields

Revision ID: 20261222_structured
Revises: 20261222_initial
Create Date: 2026-12-22
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261222_structured"
down_revision = "20261222_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("translation", sa.Text(), nullable=True))
    op.add_column("messages", sa.Column("analysis", sa.Text(), nullable=True))
    op.add_column("messages", sa.Column("my_pick", postgresql.JSONB(), nullable=True))
    op.add_column("messages", sa.Column("runner_up", postgresql.JSONB(), nullable=True))
    op.add_column("messages", sa.Column("golden_rules", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "golden_rules")
    op.drop_column("messages", "runner_up")
    op.drop_column("messages", "my_pick")
    op.drop_column("messages", "analysis")
    op.drop_column("messages", "translation")
