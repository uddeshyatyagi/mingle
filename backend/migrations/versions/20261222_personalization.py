"""add person memory progress style and import support

Revision ID: 20261222_personalization
Revises: 20261222_structured
Create Date: 2026-12-22
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261222_personalization"
down_revision = "20261222_structured"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    conversation_columns = {column["name"] for column in inspector.get_columns("conversations")}

    if "progress_status" not in conversation_columns:
        op.add_column("conversations", sa.Column("progress_status", sa.String(20), server_default="Neutral", nullable=False))
    if "progress_confidence" not in conversation_columns:
        op.add_column("conversations", sa.Column("progress_confidence", sa.Integer(), server_default="30", nullable=False))
    if "progress_explanation" not in conversation_columns:
        op.add_column("conversations", sa.Column("progress_explanation", sa.Text(), server_default="Not enough evidence yet.", nullable=False))
    if "progress_milestone" not in conversation_columns:
        op.add_column("conversations", sa.Column("progress_milestone", sa.String(50), server_default="Initial conversation", nullable=False))

    inspector = sa.inspect(bind)
    if "person_memories" not in inspector.get_table_names():
        op.create_table(
            "person_memories",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("category", sa.String(50), nullable=False, server_default="other"),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("source", sa.String(30), nullable=False, server_default="conversation"),
            sa.Column("confidence", sa.Integer(), nullable=False, server_default="70"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    indexes = {index["name"] for index in inspector.get_indexes("person_memories")} if "person_memories" in inspector.get_table_names() else set()
    if "ix_person_memories_conversation_id" not in indexes:
        op.create_index("ix_person_memories_conversation_id", "person_memories", ["conversation_id"])

    inspector = sa.inspect(bind)
    if "style_profiles" not in inspector.get_table_names():
        op.create_table(
            "style_profiles",
            sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("language", sa.String(50), nullable=False, server_default="English"),
            sa.Column("sentence_length", sa.String(30), nullable=False, server_default="Medium"),
            sa.Column("emoji_usage", sa.String(30), nullable=False, server_default="Occasional"),
            sa.Column("humor_style", sa.String(100), nullable=False, server_default="Light"),
            sa.Column("flirting_style", sa.String(100), nullable=False, server_default="Subtle"),
            sa.Column("vocabulary", sa.Text(), nullable=False, server_default=""),
            sa.Column("manually_configured", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )


def downgrade() -> None:
    op.drop_table("style_profiles")
    op.drop_index("ix_person_memories_conversation_id", "person_memories")
    op.drop_table("person_memories")
    op.drop_column("conversations", "progress_milestone")
    op.drop_column("conversations", "progress_explanation")
    op.drop_column("conversations", "progress_confidence")
    op.drop_column("conversations", "progress_status")
