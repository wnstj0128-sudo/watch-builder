"""Add rights-aware brand media and widen provider attribution.

Revision ID: d3e5f7a9b012
Revises: c2f4a6b8d901
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.models.enums import MediaStatus, RightsStatus, SourceType


revision = "d3e5f7a9b012"
down_revision = "c2f4a6b8d901"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("watch_media") as batch:
        batch.alter_column(
            "attribution_name",
            existing_type=sa.String(180),
            type_=sa.Text(),
            existing_nullable=True,
        )

    logo_type = sa.String(1000).with_variant(sa.String(600), "mysql")
    op.create_table(
        "brand_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "brand_id",
            sa.Integer(),
            sa.ForeignKey("brands.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("logo_url", logo_type, nullable=False),
        sa.Column("logo_dark_url", sa.String(1000), nullable=True),
        sa.Column("logo_light_url", sa.String(1000), nullable=True),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("source_name", sa.String(180), nullable=False),
        sa.Column("source_type", sa.Enum(SourceType, native_enum=False), nullable=False),
        sa.Column("rights_status", sa.Enum(RightsStatus, native_enum=False), nullable=False),
        sa.Column(
            "image_status",
            sa.Enum(MediaStatus, native_enum=False),
            nullable=False,
            server_default="REVIEW_REQUIRED",
        ),
        sa.Column("rights_note", sa.Text(), nullable=True),
        sa.Column("attribution_name", sa.Text(), nullable=True),
        sa.Column("license_name", sa.String(180), nullable=True),
        sa.Column("license_url", sa.String(1000), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("brand_id", "logo_url", name="uq_brand_media_logo_url"),
    )
    op.create_index("ix_brand_media_brand_id", "brand_media", ["brand_id"])
    op.create_index("ix_brand_media_source_type", "brand_media", ["source_type"])
    op.create_index("ix_brand_media_rights_status", "brand_media", ["rights_status"])
    op.create_index("ix_brand_media_image_status", "brand_media", ["image_status"])
    op.create_index("ix_brand_media_is_primary", "brand_media", ["is_primary"])


def downgrade() -> None:
    op.drop_table("brand_media")
    with op.batch_alter_table("watch_media") as batch:
        batch.alter_column(
            "attribution_name",
            existing_type=sa.Text(),
            type_=sa.String(180),
            existing_nullable=True,
        )
