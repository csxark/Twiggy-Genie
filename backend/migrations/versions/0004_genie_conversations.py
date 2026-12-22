"""Persist Genie conversation, tool, and pending confirmation state."""
from alembic import op
import sqlalchemy as sa

revision = "0004_genie_conversations"
down_revision = "0003_order_confirmations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "genie_conversations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("messages", sa.JSON(), nullable=False),
        sa.Column("tool_calls", sa.JSON(), nullable=False),
        sa.Column("ordering_context", sa.JSON(), nullable=False),
        sa.Column("pending_confirmation", sa.JSON(), nullable=True),
        sa.Column("gemini_interaction_id", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_genie_conversations_user_id", "genie_conversations", ["user_id"])
    op.create_index("ix_genie_conversations_updated_at", "genie_conversations", ["updated_at"])
    op.create_index("ix_genie_conversations_user_updated", "genie_conversations", ["user_id", "updated_at"])


def downgrade() -> None:
    op.drop_index("ix_genie_conversations_user_updated", table_name="genie_conversations")
    op.drop_index("ix_genie_conversations_updated_at", table_name="genie_conversations")
    op.drop_index("ix_genie_conversations_user_id", table_name="genie_conversations")
    op.drop_table("genie_conversations")
