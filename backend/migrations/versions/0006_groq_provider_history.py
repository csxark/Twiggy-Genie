"""Store provider-neutral chat completion history."""
from alembic import op
import sqlalchemy as sa

revision = "0006_groq_provider_history"
down_revision = "0005_dish_allergen_completeness"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("genie_conversations", sa.Column("provider_history", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("genie_conversations", "provider_history")
