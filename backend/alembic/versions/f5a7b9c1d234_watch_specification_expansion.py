"""Expand structured watch specification fields.

Revision ID: f5a7b9c1d234
Revises: e4f6a8b0c123
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "f5a7b9c1d234"
down_revision = "e4f6a8b0c123"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("watch_specifications") as batch:
        batch.add_column(sa.Column("case_length_mm", sa.Numeric(6, 2), nullable=True))
        batch.add_column(sa.Column("movement_description", sa.String(180), nullable=True))
        batch.add_column(sa.Column("power_reserve_hours", sa.Numeric(7, 2), nullable=True))
        batch.add_column(sa.Column("bezel_material", sa.String(120), nullable=True))
        batch.add_column(sa.Column("strap_color", sa.String(80), nullable=True))
        batch.add_column(sa.Column("buckle_type", sa.String(180), nullable=True))
        batch.add_column(sa.Column("weight_g", sa.Numeric(8, 2), nullable=True))
        batch.add_column(sa.Column("functions_text", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("watch_specifications") as batch:
        batch.drop_column("functions_text")
        batch.drop_column("weight_g")
        batch.drop_column("buckle_type")
        batch.drop_column("strap_color")
        batch.drop_column("bezel_material")
        batch.drop_column("power_reserve_hours")
        batch.drop_column("movement_description")
        batch.drop_column("case_length_mm")
