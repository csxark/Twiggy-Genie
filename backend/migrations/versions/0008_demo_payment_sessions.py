"""Add persistent demo payment sessions."""

from alembic import op
import sqlalchemy as sa

revision = "0008_demo_payment_sessions"
down_revision = "0007_cart_mutation_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "demo_payment_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_ref", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=False),
        sa.Column("confirmation_token_hash", sa.String(length=64), nullable=False),
        sa.Column("cart_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["genie_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_ref"),
    )
    op.create_index("ix_demo_payment_sessions_session_ref", "demo_payment_sessions", ["session_ref"])
    op.create_index("ix_demo_payment_sessions_user_id", "demo_payment_sessions", ["user_id"])
    op.create_index("ix_demo_payment_sessions_conversation_id", "demo_payment_sessions", ["conversation_id"])
    op.create_index("ix_demo_payment_sessions_confirmation_token_hash", "demo_payment_sessions", ["confirmation_token_hash"])
    op.create_index("ix_demo_payment_sessions_cart_id", "demo_payment_sessions", ["cart_id"])
    op.create_index("ix_demo_payment_sessions_status", "demo_payment_sessions", ["status"])
    op.create_index("ix_demo_payment_sessions_expires_at", "demo_payment_sessions", ["expires_at"])
    op.create_index("ix_demo_payment_sessions_order_id", "demo_payment_sessions", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_demo_payment_sessions_order_id", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_expires_at", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_status", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_cart_id", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_confirmation_token_hash", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_conversation_id", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_user_id", table_name="demo_payment_sessions")
    op.drop_index("ix_demo_payment_sessions_session_ref", table_name="demo_payment_sessions")
    op.drop_table("demo_payment_sessions")
