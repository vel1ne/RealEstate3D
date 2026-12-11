"""Store imported historical site building cards."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "6d95fb4a2e0c"
down_revision = "91b54b2e9c34"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "site_building_cards",
        sa.Column("osm_id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("card", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("site_building_cards")
