"""Add canonical part variants for color/material facets.

Revision ID: b1e8f0a2c654
Revises: a0d7e9f1b543
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "b1e8f0a2c654"
down_revision = "a0d7e9f1b543"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "part_variants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "part_id",
            sa.Integer(),
            sa.ForeignKey("parts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sku", sa.String(120), nullable=True),
        sa.Column("name", sa.String(180), nullable=True),
        sa.Column("material", sa.String(80), nullable=True),
        sa.Column("color", sa.String(80), nullable=True),
        sa.Column("end_type", sa.String(80), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("part_id", "sku", name="uq_part_variant_sku"),
    )
    op.create_index("ix_part_variants_part_id", "part_variants", ["part_id"])
    op.create_index("ix_part_variants_sku", "part_variants", ["sku"])
    op.create_index("ix_part_variants_material", "part_variants", ["material"])
    op.create_index("ix_part_variants_color", "part_variants", ["color"])
    op.create_index("ix_part_variants_end_type", "part_variants", ["end_type"])
    op.create_index("ix_part_variants_active", "part_variants", ["active"])
    with op.batch_alter_table("marketplace_offers") as batch:
        batch.add_column(sa.Column("variant_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_marketplace_offers_variant_id",
            "part_variants",
            ["variant_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_marketplace_offers_variant_id", ["variant_id"])


def downgrade() -> None:
    with op.batch_alter_table("marketplace_offers") as batch:
        batch.drop_index("ix_marketplace_offers_variant_id")
        batch.drop_constraint("fk_marketplace_offers_variant_id", type_="foreignkey")
        batch.drop_column("variant_id")
    op.drop_index("ix_part_variants_active", table_name="part_variants")
    op.drop_index("ix_part_variants_end_type", table_name="part_variants")
    op.drop_index("ix_part_variants_color", table_name="part_variants")
    op.drop_index("ix_part_variants_material", table_name="part_variants")
    op.drop_index("ix_part_variants_sku", table_name="part_variants")
    op.drop_index("ix_part_variants_part_id", table_name="part_variants")
    op.drop_table("part_variants")
