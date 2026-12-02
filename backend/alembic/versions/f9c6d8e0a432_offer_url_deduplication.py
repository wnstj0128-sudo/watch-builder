"""Add normalized marketplace offer URL deduplication.

Revision ID: f9c6d8e0a432
Revises: e8b5c7d9f321
"""

from collections.abc import Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import sqlalchemy as sa
from alembic import op


revision = "f9c6d8e0a432"
down_revision = "e8b5c7d9f321"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _normalize(value: str) -> str | None:
    parsed = urlsplit(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    port = f":{parsed.port}" if parsed.port and parsed.port != 443 else ""
    path = parsed.path.rstrip("/") or "/"
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    return urlunsplit(("https", host + port, path, query, ""))


def upgrade() -> None:
    op.add_column("marketplace_offers", sa.Column("normalized_product_url", sa.String(1000), nullable=True))
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id, product_url FROM marketplace_offers")).all()
    seen: set[str] = set()
    for offer_id, product_url in rows:
        normalized = _normalize(product_url)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        connection.execute(
            sa.text("UPDATE marketplace_offers SET normalized_product_url=:url WHERE id=:id"),
            {"url": normalized, "id": offer_id},
        )
    op.create_index(
        "ix_marketplace_offers_normalized_product_url",
        "marketplace_offers",
        ["normalized_product_url"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_marketplace_offers_normalized_product_url", table_name="marketplace_offers")
    op.drop_column("marketplace_offers", "normalized_product_url")
