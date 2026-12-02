"""Add market facets, availability provenance and candidate workflow.

Revision ID: a0d7e9f1b543
Revises: f9c6d8e0a432
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "a0d7e9f1b543"
down_revision = "f9c6d8e0a432"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OLD_VERIFICATION = sa.Enum(
    "VERIFIED", "SAMPLE", "UNVERIFIED", "PLACEHOLDER",
    name="verificationstatus", native_enum=False,
)
NEW_VERIFICATION = sa.Enum(
    "VERIFIED", "OFFICIAL_VERIFIED", "TRUSTED_VERIFIED", "REVIEWED",
    "SAMPLE", "UNVERIFIED", "PLACEHOLDER",
    name="verificationstatus", native_enum=False,
)
OLD_LIFECYCLE = sa.Enum(
    "ACTIVE", "OUT_OF_STOCK", "ENDED", "UNKNOWN", "BROKEN",
    name="offerlifecyclestatus", native_enum=False,
)
NEW_LIFECYCLE = sa.Enum(
    "ACTIVE", "ACTIVE_VERIFIED", "ACTIVE_URL_ONLY", "OUT_OF_STOCK",
    "ENDED", "UNKNOWN", "BROKEN",
    name="offerlifecyclestatus", native_enum=False,
)


def upgrade() -> None:
    with op.batch_alter_table("watches") as batch:
        batch.alter_column(
            "verification_status",
            existing_type=OLD_VERIFICATION,
            type_=NEW_VERIFICATION,
            existing_nullable=False,
        )
    with op.batch_alter_table("parts") as batch:
        batch.alter_column(
            "verification_status",
            existing_type=OLD_VERIFICATION,
            type_=NEW_VERIFICATION,
            existing_nullable=False,
        )
        batch.add_column(sa.Column("gtin", sa.String(32), nullable=True))
        batch.add_column(sa.Column("upc", sa.String(32), nullable=True))
        batch.add_column(sa.Column("ean", sa.String(32), nullable=True))
        batch.create_index("ix_parts_gtin", ["gtin"], unique=True)
        batch.create_index("ix_parts_upc", ["upc"], unique=True)
        batch.create_index("ix_parts_ean", ["ean"], unique=True)
    with op.batch_alter_table("part_specifications") as batch:
        batch.add_column(sa.Column("length_mm", sa.Numeric(7, 2), nullable=True))
        batch.add_column(sa.Column("shoulder_type", sa.String(80), nullable=True))
        batch.add_column(sa.Column("coverage_type", sa.String(80), nullable=True))
        batch.add_column(sa.Column("compatible_watch_model", sa.String(180), nullable=True))
        batch.create_index("ix_part_specifications_length_mm", ["length_mm"])
        batch.create_index("ix_part_specifications_shoulder_type", ["shoulder_type"])
        batch.create_index("ix_part_specifications_coverage_type", ["coverage_type"])
        batch.create_index("ix_part_specifications_compatible_watch_model", ["compatible_watch_model"])
    with op.batch_alter_table("marketplace_offers") as batch:
        batch.alter_column(
            "lifecycle_status",
            existing_type=OLD_LIFECYCLE,
            type_=NEW_LIFECYCLE,
            existing_nullable=False,
        )
        batch.add_column(
            sa.Column("availability_source", sa.String(32), nullable=False, server_default="UNKNOWN")
        )
        batch.add_column(sa.Column("availability_checked_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("price_checked_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("url_checked_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_index("ix_marketplace_offers_availability_checked_at", ["availability_checked_at"])

    op.create_table(
        "compatibility_candidates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("parts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_product_id", sa.Integer(), sa.ForeignKey("external_products.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="DISCOVERED"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("watch_id", "part_id", "external_product_id", name="uq_compat_candidate"),
    )
    op.create_index("ix_compatibility_candidates_watch_id", "compatibility_candidates", ["watch_id"])
    op.create_index("ix_compatibility_candidates_part_id", "compatibility_candidates", ["part_id"])
    op.create_index("ix_compatibility_candidates_external_product_id", "compatibility_candidates", ["external_product_id"])
    op.create_index("ix_compatibility_candidates_status", "compatibility_candidates", ["status"])

    op.create_table(
        "offer_price_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("offer_id", sa.Integer(), sa.ForeignKey("marketplace_offers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("offer_id", "price", "currency", "observed_at", name="uq_offer_price_observation"),
    )
    op.create_index("ix_offer_price_history_offer_id", "offer_price_history", ["offer_id"])
    op.create_index("ix_offer_price_history_observed_at", "offer_price_history", ["observed_at"])
    op.execute(sa.text(
        "INSERT INTO offer_price_history (offer_id, price, currency, observed_at) "
        "SELECT id, price, currency, COALESCE(last_checked_at, CURRENT_TIMESTAMP) "
        "FROM marketplace_offers WHERE price IS NOT NULL"
    ))


def downgrade() -> None:
    op.drop_index("ix_offer_price_history_observed_at", table_name="offer_price_history")
    op.drop_index("ix_offer_price_history_offer_id", table_name="offer_price_history")
    op.drop_table("offer_price_history")
    op.drop_index("ix_compatibility_candidates_status", table_name="compatibility_candidates")
    op.drop_index("ix_compatibility_candidates_external_product_id", table_name="compatibility_candidates")
    op.drop_index("ix_compatibility_candidates_part_id", table_name="compatibility_candidates")
    op.drop_index("ix_compatibility_candidates_watch_id", table_name="compatibility_candidates")
    op.drop_table("compatibility_candidates")
    with op.batch_alter_table("marketplace_offers") as batch:
        batch.drop_index("ix_marketplace_offers_availability_checked_at")
        batch.drop_column("url_checked_at")
        batch.drop_column("price_checked_at")
        batch.drop_column("availability_checked_at")
        batch.drop_column("availability_source")
        batch.alter_column(
            "lifecycle_status", existing_type=NEW_LIFECYCLE, type_=OLD_LIFECYCLE, existing_nullable=False
        )
    with op.batch_alter_table("part_specifications") as batch:
        batch.drop_index("ix_part_specifications_compatible_watch_model")
        batch.drop_index("ix_part_specifications_coverage_type")
        batch.drop_index("ix_part_specifications_shoulder_type")
        batch.drop_index("ix_part_specifications_length_mm")
        batch.drop_column("compatible_watch_model")
        batch.drop_column("coverage_type")
        batch.drop_column("shoulder_type")
        batch.drop_column("length_mm")
    with op.batch_alter_table("parts") as batch:
        batch.drop_index("ix_parts_ean")
        batch.drop_index("ix_parts_upc")
        batch.drop_index("ix_parts_gtin")
        batch.drop_column("ean")
        batch.drop_column("upc")
        batch.drop_column("gtin")
        batch.alter_column(
            "verification_status", existing_type=NEW_VERIFICATION, type_=OLD_VERIFICATION, existing_nullable=False
        )
    with op.batch_alter_table("watches") as batch:
        batch.alter_column(
            "verification_status", existing_type=NEW_VERIFICATION, type_=OLD_VERIFICATION, existing_nullable=False
        )
