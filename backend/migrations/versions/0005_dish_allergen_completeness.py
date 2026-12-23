"""Track whether dish allergen metadata is known and complete."""
from alembic import op
import sqlalchemy as sa

revision = "0005_dish_allergen_completeness"
down_revision = "0004_genie_conversations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("dishes", sa.Column("allergens_known", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("dishes", "allergens_known")
