"""Add availability and provenance to catalog properties.

Revision ID: 91b54b2e9c34
Revises: a527742adaeb
"""

import sqlalchemy as sa

from alembic import op

revision = "91b54b2e9c34"
down_revision = "a527742adaeb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "properties",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.add_column(
        "properties",
        sa.Column(
            "availability", sa.String(16), server_default="unknown", nullable=False
        ),
    )
    op.add_column("properties", sa.Column("source_url", sa.String(2083)))
    op.add_column(
        "properties", sa.Column("availability_checked_at", sa.DateTime(timezone=True))
    )
    op.create_check_constraint(
        "ck_property_availability",
        "properties",
        "availability IN ('available', 'unavailable', 'unknown')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_property_availability", "properties", type_="check")
    op.drop_column("properties", "availability_checked_at")
    op.drop_column("properties", "source_url")
    op.drop_column("properties", "availability")
    op.drop_column("properties", "created_at")
