"""data ingestion architecture

Revision ID: 8c3f2a1d9e10
Revises: f912693320a6
"""

from alembic import op
import sqlalchemy as sa


revision = "8c3f2a1d9e10"
down_revision = "f912693320a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "watch_aliases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alias", sa.String(180), nullable=False),
        sa.Column("normalized_alias", sa.String(180), nullable=False),
        sa.Column("alias_type", sa.String(18), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("normalized_alias"),
    )
    op.create_index("ix_watch_aliases_watch_id", "watch_aliases", ["watch_id"])
    op.create_index("ix_watch_aliases_normalized_alias", "watch_aliases", ["normalized_alias"], unique=True)
    op.create_index("ix_watch_aliases_alias_type", "watch_aliases", ["alias_type"])

    op.create_table(
        "watch_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_type", sa.String(40), nullable=False, server_default="IMAGE"),
        sa.Column("image_url", sa.String(1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(1000)),
        sa.Column("local_path", sa.String(500)),
        sa.Column("source_type", sa.String(19), nullable=False),
        sa.Column("source_name", sa.String(180), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("rights_status", sa.String(15), nullable=False),
        sa.Column("rights_note", sa.Text()),
        sa.Column("attribution_name", sa.String(180)),
        sa.Column("license_name", sa.String(180)),
        sa.Column("license_url", sa.String(1000)),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("width", sa.Integer()),
        sa.Column("height", sa.Integer()),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("watch_id", "image_url", name="uq_watch_media_url"),
    )
    for name, columns in (
        ("ix_watch_media_watch_id", ["watch_id"]),
        ("ix_watch_media_source_type", ["source_type"]),
        ("ix_watch_media_rights_status", ["rights_status"]),
        ("ix_watch_media_is_primary", ["is_primary"]),
    ):
        op.create_index(name, "watch_media", columns)

    op.create_table(
        "watch_data_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(120), nullable=False),
        sa.Column("value", sa.Text()),
        sa.Column("source_type", sa.String(19), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("source_name", sa.String(180), nullable=False),
        sa.Column("verification_status", sa.String(15), nullable=False),
        sa.Column("ingestion_status", sa.String(15), nullable=False, server_default="REVIEW_REQUIRED"),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("watch_id", "field_name", "source_url", name="uq_watch_field_source"),
    )
    for name, columns in (
        ("ix_watch_data_sources_watch_id", ["watch_id"]),
        ("ix_watch_data_sources_field_name", ["field_name"]),
        ("ix_watch_data_sources_source_type", ["source_type"]),
        ("ix_watch_data_sources_verification_status", ["verification_status"]),
        ("ix_watch_data_sources_ingestion_status", ["ingestion_status"]),
    ):
        op.create_index(name, "watch_data_sources", columns)

    with op.batch_alter_table("parts") as batch:
        batch.add_column(sa.Column("manufacturer", sa.String(180)))
        batch.add_column(sa.Column("manufacturer_part_number", sa.String(120)))
        batch.add_column(sa.Column("normalized_part_number", sa.String(120)))
        batch.add_column(sa.Column("official_product_url", sa.String(1000)))
        batch.add_column(sa.Column("primary_image_url", sa.String(1000)))
        batch.add_column(sa.Column("source_type", sa.String(19)))
        batch.add_column(sa.Column("source_url", sa.String(1000)))
        batch.create_unique_constraint("uq_parts_normalized_part_number", ["normalized_part_number"])
        batch.create_index("ix_parts_manufacturer", ["manufacturer"])
        batch.create_index("ix_parts_normalized_part_number", ["normalized_part_number"], unique=True)

    op.create_table(
        "part_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("parts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("image_url", sa.String(1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(1000)),
        sa.Column("source_type", sa.String(19), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("source_name", sa.String(180), nullable=False),
        sa.Column("rights_status", sa.String(15), nullable=False),
        sa.Column("rights_note", sa.Text()),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("width", sa.Integer()),
        sa.Column("height", sa.Integer()),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("part_id", "image_url", name="uq_part_media_url"),
    )
    for name, columns in (
        ("ix_part_media_part_id", ["part_id"]),
        ("ix_part_media_source_type", ["source_type"]),
        ("ix_part_media_rights_status", ["rights_status"]),
        ("ix_part_media_is_primary", ["is_primary"]),
    ):
        op.create_index(name, "part_media", columns)

    op.create_table(
        "compatibility_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("compatibility_id", sa.Integer(), sa.ForeignKey("compatibilities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_type", sa.String(26), nullable=False),
        sa.Column("source_name", sa.String(180), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("compatibility_id", "evidence_type", "source_url", name="uq_compat_evidence"),
    )
    op.create_index("ix_compatibility_evidence_compatibility_id", "compatibility_evidence", ["compatibility_id"])
    op.create_index("ix_compatibility_evidence_evidence_type", "compatibility_evidence", ["evidence_type"])

    op.create_table(
        "external_products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("marketplace_id", sa.Integer(), sa.ForeignKey("marketplaces.id"), nullable=False),
        sa.Column("external_product_id", sa.String(180), nullable=False),
        sa.Column("raw_title", sa.String(500), nullable=False),
        sa.Column("raw_brand", sa.String(180)),
        sa.Column("raw_model", sa.String(180)),
        sa.Column("raw_specs", sa.JSON(), nullable=False),
        sa.Column("raw_image_url", sa.String(1000)),
        sa.Column("raw_product_url", sa.String(1000), nullable=False),
        sa.Column("mapped_part_id", sa.Integer(), sa.ForeignKey("parts.id")),
        sa.Column("mapping_confidence", sa.Numeric(5, 4)),
        sa.Column("mapping_status", sa.String(15), nullable=False, server_default="UNMAPPED"),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("marketplace_id", "external_product_id", name="uq_external_market_product"),
    )
    op.create_index("ix_external_products_marketplace_id", "external_products", ["marketplace_id"])
    op.create_index("ix_external_products_mapped_part_id", "external_products", ["mapped_part_id"])
    op.create_index("ix_external_products_mapping_status", "external_products", ["mapping_status"])

    with op.batch_alter_table("marketplace_offers") as batch:
        batch.add_column(sa.Column("lifecycle_status", sa.String(12), nullable=False, server_default="UNKNOWN"))
        batch.create_index("ix_marketplace_offers_lifecycle_status", ["lifecycle_status"])


def downgrade() -> None:
    with op.batch_alter_table("marketplace_offers") as batch:
        batch.drop_index("ix_marketplace_offers_lifecycle_status")
        batch.drop_column("lifecycle_status")
    op.drop_table("external_products")
    op.drop_table("compatibility_evidence")
    op.drop_table("part_media")
    with op.batch_alter_table("parts") as batch:
        batch.drop_index("ix_parts_normalized_part_number")
        batch.drop_index("ix_parts_manufacturer")
        batch.drop_constraint("uq_parts_normalized_part_number", type_="unique")
        for column in ("source_url", "source_type", "primary_image_url", "official_product_url", "normalized_part_number", "manufacturer_part_number", "manufacturer"):
            batch.drop_column(column)
    op.drop_table("watch_data_sources")
    op.drop_table("watch_media")
    op.drop_table("watch_aliases")
