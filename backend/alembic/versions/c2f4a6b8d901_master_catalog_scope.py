"""Add master-brand scope, publication gates, and Korean offer metadata.

Revision ID: c2f4a6b8d901
Revises: b1e8f0a2c654
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "c2f4a6b8d901"
down_revision = "b1e8f0a2c654"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("brands") as batch:
        batch.add_column(sa.Column("canonical_name", sa.String(160), nullable=True))
        batch.add_column(sa.Column("korean_name", sa.String(160), nullable=True))
        batch.add_column(sa.Column("english_name", sa.String(160), nullable=True))
        batch.add_column(sa.Column("brand_type", sa.String(32), server_default="UNKNOWN", nullable=False))
        batch.add_column(sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False))
        batch.add_column(sa.Column("data_status", sa.String(32), server_default="SCOPE_ONLY", nullable=False))
        batch.add_column(sa.Column("master_scope", sa.Boolean(), server_default=sa.false(), nullable=False))
        batch.add_column(sa.Column("catalog_tier", sa.Integer(), nullable=True))
        batch.create_index("ix_brands_canonical_name", ["canonical_name"])
        batch.create_index("ix_brands_korean_name", ["korean_name"])
        batch.create_index("ix_brands_english_name", ["english_name"])
        batch.create_index("ix_brands_brand_type", ["brand_type"])
        batch.create_index("ix_brands_active", ["active"])
        batch.create_index("ix_brands_data_status", ["data_status"])
        batch.create_index("ix_brands_master_scope", ["master_scope"])
        batch.create_index("ix_brands_catalog_tier", ["catalog_tier"])

    op.execute("UPDATE brands SET canonical_name = name, english_name = name WHERE canonical_name IS NULL")

    op.create_table(
        "brand_aliases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alias", sa.String(180), nullable=False),
        sa.Column("normalized_alias", sa.String(180), nullable=False),
        sa.Column("locale", sa.String(16), nullable=True),
        sa.Column("review_required", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("brand_id", "normalized_alias", name="uq_brand_alias_brand_normalized"),
    )
    op.create_index("ix_brand_aliases_brand_id", "brand_aliases", ["brand_id"])
    op.create_index("ix_brand_aliases_normalized_alias", "brand_aliases", ["normalized_alias"])
    op.create_index("ix_brand_aliases_locale", "brand_aliases", ["locale"])
    op.create_index("ix_brand_aliases_review_required", "brand_aliases", ["review_required"])

    op.create_table(
        "import_brand_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider_name", sa.String(160), nullable=False),
        sa.Column("status", sa.String(32), server_default="PENDING", nullable=False),
        sa.Column("checkpoint", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("discovered_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("imported_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("review_required_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("brand_id", "provider_name", name="uq_import_brand_provider"),
    )
    for column in ("brand_id", "provider_name", "status"):
        op.create_index(f"ix_import_brand_jobs_{column}", "import_brand_jobs", [column])

    with op.batch_alter_table("watches") as batch:
        batch.add_column(sa.Column("publication_status", sa.String(32), server_default="DISCOVERED", nullable=False))
        batch.add_column(sa.Column("publishable_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_index("ix_watches_publication_status", ["publication_status"])
        batch.create_index("ix_watches_publishable_at", ["publishable_at"])

    for table_name in ("watch_media", "part_media"):
        with op.batch_alter_table(table_name) as batch:
            batch.add_column(sa.Column("image_status", sa.String(24), server_default="REVIEW_REQUIRED", nullable=False))
            batch.add_column(sa.Column("content_hash", sa.String(64), nullable=True))
            batch.create_index(f"ix_{table_name}_image_status", ["image_status"])
            batch.create_index(f"ix_{table_name}_content_hash", ["content_hash"])
    op.execute("UPDATE watch_media SET image_status = 'ACTIVE' WHERE rights_status = 'APPROVED'")
    op.execute("UPDATE part_media SET image_status = 'ACTIVE' WHERE rights_status = 'APPROVED'")

    with op.batch_alter_table("marketplace_offers") as batch:
        batch.add_column(sa.Column("market_region", sa.String(2), nullable=True))
        batch.add_column(sa.Column("ships_to_korea", sa.Boolean(), nullable=True))
        batch.add_column(sa.Column("domestic_shipping", sa.Boolean(), server_default=sa.false(), nullable=False))
        batch.add_column(sa.Column("shipping_origin", sa.String(80), nullable=True))
        batch.add_column(sa.Column("shipping_info", sa.Text(), nullable=True))
        batch.create_index("ix_marketplace_offers_market_region", ["market_region"])
        batch.create_index("ix_marketplace_offers_ships_to_korea", ["ships_to_korea"])
        batch.create_index("ix_marketplace_offers_domestic_shipping", ["domestic_shipping"])
        batch.create_index("ix_marketplace_offers_shipping_origin", ["shipping_origin"])

    op.create_table(
        "marketplace_offer_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("offer_id", sa.Integer(), sa.ForeignKey("marketplace_offers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("image_url", sa.String(1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(1000), nullable=True),
        sa.Column("medium_url", sa.String(1000), nullable=True),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("rights_status", sa.String(32), nullable=False),
        sa.Column("image_status", sa.String(24), server_default="REVIEW_REQUIRED", nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("offer_id", "image_url", name="uq_offer_media_url"),
    )
    for column in ("offer_id", "source_type", "rights_status", "image_status", "content_hash", "is_primary", "last_checked_at"):
        op.create_index(f"ix_marketplace_offer_media_{column}", "marketplace_offer_media", [column])


def downgrade() -> None:
    for column in ("offer_id", "source_type", "rights_status", "image_status", "content_hash", "is_primary", "last_checked_at"):
        op.drop_index(f"ix_marketplace_offer_media_{column}", table_name="marketplace_offer_media")
    op.drop_table("marketplace_offer_media")
    with op.batch_alter_table("marketplace_offers") as batch:
        for index in ("market_region", "ships_to_korea", "domestic_shipping", "shipping_origin"):
            batch.drop_index(f"ix_marketplace_offers_{index}")
        for column in ("shipping_info", "shipping_origin", "domestic_shipping", "ships_to_korea", "market_region"):
            batch.drop_column(column)
    for table_name in ("part_media", "watch_media"):
        with op.batch_alter_table(table_name) as batch:
            batch.drop_index(f"ix_{table_name}_content_hash")
            batch.drop_index(f"ix_{table_name}_image_status")
            batch.drop_column("content_hash")
            batch.drop_column("image_status")
    with op.batch_alter_table("watches") as batch:
        batch.drop_index("ix_watches_publishable_at")
        batch.drop_index("ix_watches_publication_status")
        batch.drop_column("publishable_at")
        batch.drop_column("publication_status")
    for column in ("brand_id", "provider_name", "status"):
        op.drop_index(f"ix_import_brand_jobs_{column}", table_name="import_brand_jobs")
    op.drop_table("import_brand_jobs")
    for column in ("brand_id", "normalized_alias", "locale", "review_required"):
        op.drop_index(f"ix_brand_aliases_{column}", table_name="brand_aliases")
    op.drop_table("brand_aliases")
    with op.batch_alter_table("brands") as batch:
        for index in ("canonical_name", "korean_name", "english_name", "brand_type", "active", "data_status", "master_scope", "catalog_tier"):
            batch.drop_index(f"ix_brands_{index}")
        for column in ("catalog_tier", "master_scope", "data_status", "active", "brand_type", "english_name", "korean_name", "canonical_name"):
            batch.drop_column(column)
