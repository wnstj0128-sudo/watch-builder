"""Add marketplace observations, durable search cache, health and clicks.

Existing catalog/compatibility tables and real data are not changed.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "a260909_marketplace"
down_revision = "f5a7b9c1d234"
branch_labels = None
depends_on = None


def timestamps():
    return [sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)]


def upgrade():
    json_type = sa.JSON().with_variant(JSONB(), "postgresql")
    op.create_table("marketplace_listings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("marketplace", sa.String(24), nullable=False),
        sa.Column("external_product_id", sa.String(200)),
        sa.Column("identity_key", sa.String(64), nullable=False),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("parts.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(1000), nullable=False),
        sa.Column("image_url", sa.Text()),
        sa.Column("price", sa.Numeric(16, 4)),
        sa.Column("currency", sa.String(8)),
        sa.Column("original_price", sa.Numeric(16, 4)),
        sa.Column("seller", sa.String(255)),
        sa.Column("product_url", sa.Text()),
        sa.Column("affiliate_url", sa.Text()),
        sa.Column("availability", sa.String(24), nullable=False),
        sa.Column("shipping_info", json_type),
        sa.Column("rating", sa.Numeric(8, 3)),
        sa.Column("review_count", sa.Integer()),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_available_at", sa.DateTime(timezone=True)),
        *timestamps(),
        sa.UniqueConstraint("marketplace", "external_product_id", name="uq_listing_external"),
        sa.UniqueConstraint("marketplace", "identity_key", name="uq_listing_identity"))
    op.create_index("ix_marketplace_listings_part_id", "marketplace_listings", ["part_id"])
    op.create_index("ix_listing_freshness", "marketplace_listings", ["marketplace", "last_checked_at"])
    op.create_table("marketplace_search_cache",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cache_key", sa.String(64), nullable=False, unique=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("part_type", sa.String(32), nullable=False),
        sa.Column("marketplace", sa.String(24), nullable=False),
        sa.Column("listing_ids", json_type, nullable=False),
        sa.Column("queries", json_type, nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("error_code", sa.String(64)),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refresh_until", sa.DateTime(timezone=True), nullable=False),
        *timestamps())
    op.create_index("ix_search_watch_type", "marketplace_search_cache", ["watch_id", "part_type", "marketplace"])
    op.create_table("marketplace_provider_state",
        sa.Column("marketplace", sa.String(24), primary_key=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(64)),
        sa.Column("last_status", sa.String(32)),
        sa.Column("retry_at", sa.DateTime(timezone=True)))
    op.create_table("marketplace_listing_clicks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="SET NULL")),
        sa.Column("listing_id", sa.Integer(), sa.ForeignKey("marketplace_listings.id", ondelete="SET NULL")),
        sa.Column("marketplace", sa.String(24), nullable=False),
        sa.Column("part_type", sa.String(32), nullable=False),
        sa.Column("purchase_url_type", sa.String(12), nullable=False),
        sa.Column("clicked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_marketplace_listing_clicks_clicked_at", "marketplace_listing_clicks", ["clicked_at"])


def downgrade():
    op.drop_table("marketplace_listing_clicks")
    op.drop_table("marketplace_provider_state")
    op.drop_table("marketplace_search_cache")
    op.drop_table("marketplace_listings")
