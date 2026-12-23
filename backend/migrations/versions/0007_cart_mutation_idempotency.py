"""Add server-side idempotency records for cart mutations.

Revision ID: 0007_cart_mutation_idempotency
Revises: 0006_groq_provider_history
Create Date: 2026-12-24
"""

from alembic import op
import sqlalchemy as sa


revision = "0007_cart_mutation_idempotency"
down_revision = "0006_groq_provider_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cart_mutation_idempotency",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(length=128), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("response_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "request_key", name="uq_cart_mutation_user_key"),
    )
    op.create_index("ix_cart_mutation_idempotency_user_id", "cart_mutation_idempotency", ["user_id"])
    op.create_index("ix_cart_mutation_idempotency_request_key", "cart_mutation_idempotency", ["request_key"])


def downgrade() -> None:
    op.drop_index("ix_cart_mutation_idempotency_request_key", table_name="cart_mutation_idempotency")
    op.drop_index("ix_cart_mutation_idempotency_user_id", table_name="cart_mutation_idempotency")
    op.drop_table("cart_mutation_idempotency")
