"""Add explicit marketplace media display and cache policy.

Revision ID: e4f6a8b0c123
Revises: d3e5f7a9b012
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "e4f6a8b0c123"
down_revision = "d3e5f7a9b012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("marketplace_offer_media") as batch:
        batch.add_column(
            sa.Column(
                "display_allowed",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch.add_column(
            sa.Column(
                "cache_allowed",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch.create_index(
            "ix_marketplace_offer_media_display_allowed",
            ["display_allowed"],
        )


def downgrade() -> None:
    with op.batch_alter_table("marketplace_offer_media") as batch:
        batch.drop_index("ix_marketplace_offer_media_display_allowed")
        batch.drop_column("cache_allowed")
        batch.drop_column("display_allowed")
