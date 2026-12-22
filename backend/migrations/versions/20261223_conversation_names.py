"""name existing generic conversations

Revision ID: 20261223_names
Revises: 20261222_personalization
Create Date: 2026-12-23
"""

from alembic import op


revision = "20261223_names"
down_revision = "20261222_personalization"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        WITH named AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       ORDER BY created_at ASC, id ASC
                   ) AS position
            FROM conversations
            WHERE title IS NULL
               OR BTRIM(title) = ''
               OR title IN ('New conversation', 'Mingle', 'Mingle AI')
        )
        UPDATE conversations
        SET title = 'Kuchu Puchu ' || named.position
        FROM named
        WHERE conversations.id = named.id
        """
    )


def downgrade() -> None:
    # Preserve user-visible names; reversing this migration must not destroy
    # legitimate renames or replace names with placeholder text.
    pass
