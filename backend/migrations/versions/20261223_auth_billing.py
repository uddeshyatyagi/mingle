"""add authentication billing usage and user ownership

Revision ID: 20261223_auth_billing
Revises: 20261223_names
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261223_auth_billing"
down_revision = "20261223_names"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("name", sa.String(200), nullable=False, server_default="Mingle User"),
            sa.Column("email", sa.String(320), nullable=True, unique=True),
            sa.Column("phone", sa.String(32), nullable=True, unique=True),
            sa.Column("avatar_url", sa.String(1000), nullable=True),
            sa.Column("auth_provider", sa.String(30), nullable=False, server_default="otp"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )

    conversation_columns = {column["name"] for column in inspector.get_columns("conversations")}
    if "user_id" not in conversation_columns:
        op.add_column("conversations", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
        op.create_foreign_key(
            "fk_conversations_user_id_users",
            "conversations",
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )

    if "otp_challenges" not in tables:
        op.create_table(
            "otp_challenges",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("channel", sa.String(10), nullable=False),
            sa.Column("recipient_hash", sa.String(64), nullable=False),
            sa.Column("otp_salt", sa.String(64), nullable=False),
            sa.Column("otp_hash", sa.String(64), nullable=False),
            sa.Column("masked_recipient", sa.String(200), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("resend_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("request_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("window_started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_otp_challenges_recipient_hash", "otp_challenges", ["recipient_hash"])

    if "auth_sessions" not in tables:
        op.create_table(
            "auth_sessions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_auth_sessions_token_hash", "auth_sessions", ["token_hash"])
        op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])

    if "usage_accounts" not in tables:
        op.create_table(
            "usage_accounts",
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("free_words_remaining", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("allowance_reset_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("subscription_active_until", sa.DateTime(timezone=True), nullable=True),
            sa.Column("subscription_status", sa.String(20), nullable=False, server_default="inactive"),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )

    if "usage_events" not in tables:
        op.create_table(
            "usage_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("words", sa.Integer(), nullable=False),
            sa.Column("billing_source", sa.String(20), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_usage_events_user_id", "usage_events", ["user_id"])

    if "subscriptions" not in tables:
        op.create_table(
            "subscriptions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="inactive"),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("amount_inr", sa.Integer(), nullable=False),
            sa.Column("duration_days", sa.Integer(), nullable=False),
            sa.Column("provider", sa.String(30), nullable=False, server_default="razorpay"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])

    if "payment_orders" not in tables:
        op.create_table(
            "payment_orders",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("provider_order_id", sa.String(200), nullable=False, unique=True),
            sa.Column("amount_paise", sa.Integer(), nullable=False),
            sa.Column("currency", sa.String(10), nullable=False, server_default="INR"),
            sa.Column("status", sa.String(30), nullable=False, server_default="created"),
            sa.Column("receipt", sa.String(200), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_payment_orders_user_id", "payment_orders", ["user_id"])

    if "payment_events" not in tables:
        op.create_table(
            "payment_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("provider_event_id", sa.String(200), nullable=False, unique=True),
            sa.Column("provider_order_id", sa.String(200), nullable=True),
            sa.Column("payment_id", sa.String(200), nullable=True),
            sa.Column("signature_valid", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )


def downgrade() -> None:
    # Preserve user, auth, usage and billing data. Alembic downgrade is not
    # allowed to erase security/audit records or account ownership.
    pass
