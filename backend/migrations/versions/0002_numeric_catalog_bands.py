"""Preserve numeric source types for price and spice bands."""
from alembic import op
import sqlalchemy as sa

revision = "0002_numeric_catalog_bands"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("restaurants") as batch:
        batch.alter_column("price_band", existing_type=sa.String(length=30), type_=sa.Integer(), existing_nullable=False, postgresql_using="price_band::integer")
    with op.batch_alter_table("dishes") as batch:
        batch.alter_column("spice_level", existing_type=sa.String(length=30), type_=sa.Integer(), existing_nullable=False, postgresql_using="spice_level::integer")


def downgrade() -> None:
    with op.batch_alter_table("dishes") as batch:
        batch.alter_column("spice_level", existing_type=sa.Integer(), type_=sa.String(length=30), existing_nullable=False)
    with op.batch_alter_table("restaurants") as batch:
        batch.alter_column("price_band", existing_type=sa.Integer(), type_=sa.String(length=30), existing_nullable=False)
