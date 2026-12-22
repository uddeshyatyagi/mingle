"""security hardening oauth state and payment uniqueness

Revision ID: 20261223_security
Revises: 20261223_auth_billing
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261223_security"
down_revision = "20261223_auth_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "oauth_states" not in tables:
        op.create_table(
            "oauth_states",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("provider", sa.String(20), nullable=False),
            sa.Column("nonce_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_oauth_states_nonce_hash", "oauth_states", ["nonce_hash"], unique=True)

    subscription_columns = {column["name"] for column in inspector.get_columns("subscriptions")}
    if "provider_payment_id" not in subscription_columns:
        op.add_column("subscriptions", sa.Column("provider_payment_id", sa.String(200), nullable=True))
        op.create_unique_constraint(
            "uq_subscriptions_provider_payment_id",
            "subscriptions",
            ["provider_payment_id"],
        )

    payment_columns = {column["name"] for column in inspector.get_columns("payment_events")}
    payment_indexes = {index["name"] for index in inspector.get_indexes("payment_events")}
    if "payment_id" in payment_columns and "uq_payment_events_payment_id" not in payment_indexes:
        op.create_unique_constraint(
            "uq_payment_events_payment_id",
            "payment_events",
            ["payment_id"],
        )


def downgrade() -> None:
    # Preserve authentication, payment and OAuth records because undoing them
    # could destroy security/audit state. This revision is intentionally data-preserving.
    pass
