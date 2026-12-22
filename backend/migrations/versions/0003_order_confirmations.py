"""Persist one-use order confirmations and delivery snapshots."""
from alembic import op
import sqlalchemy as sa

revision = "0003_order_confirmations"
down_revision = "0002_numeric_catalog_bands"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    with op.batch_alter_table("orders") as batch:
        batch.add_column(sa.Column("delivery_address", sa.Text(), nullable=True))
        batch.add_column(sa.Column("special_instructions", sa.Text(), nullable=True))
        batch.add_column(sa.Column("eta_minutes", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("prep_minutes", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("travel_minutes", sa.Integer(), nullable=True))
    op.create_table(
        "order_confirmations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cart_id", sa.Integer(), sa.ForeignKey("carts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("total", sa.Numeric(10, 2), nullable=False),
        sa.Column("delivery_address", sa.Text(), nullable=False),
        sa.Column("special_instructions", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("high_value_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_order_confirmations_token_hash"),
    )
    op.create_index("ix_order_confirmations_token_hash", "order_confirmations", ["token_hash"])
    op.create_index("ix_order_confirmations_user_id", "order_confirmations", ["user_id"])
    op.create_index("ix_order_confirmations_cart_id", "order_confirmations", ["cart_id"])
    op.create_index("ix_order_confirmations_expires_at", "order_confirmations", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_order_confirmations_expires_at", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_cart_id", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_user_id", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_token_hash", table_name="order_confirmations")
    op.drop_table("order_confirmations")
    with op.batch_alter_table("orders") as batch:
        batch.drop_column("travel_minutes")
        batch.drop_column("prep_minutes")
        batch.drop_column("eta_minutes")
        batch.drop_column("special_instructions")
        batch.drop_column("delivery_address")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("is_active")
