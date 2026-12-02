"""Allow ambiguous aliases while keeping canonical references unique.

Revision ID: e8b5c7d9f321
Revises: d7a4b6c8e210
"""

from collections.abc import Sequence

from alembic import op


revision = "e8b5c7d9f321"
down_revision = "d7a4b6c8e210"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _replace_aliases_sqlite(unique_columns: str, constraint_name: str) -> None:
    op.execute(f"""
        CREATE TABLE watch_aliases_v4 (
            id INTEGER NOT NULL PRIMARY KEY,
            watch_id INTEGER NOT NULL REFERENCES watches(id) ON DELETE CASCADE,
            brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
            alias VARCHAR(180) NOT NULL,
            normalized_alias VARCHAR(180) NOT NULL,
            alias_type VARCHAR(18) NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
            CONSTRAINT {constraint_name} UNIQUE ({unique_columns})
        )
    """)
    op.execute("""
        INSERT INTO watch_aliases_v4
            (id, watch_id, brand_id, alias, normalized_alias, alias_type, created_at, updated_at)
        SELECT id, watch_id, brand_id, alias, normalized_alias, alias_type, created_at, updated_at
        FROM watch_aliases
    """)
    op.drop_table("watch_aliases")
    op.rename_table("watch_aliases_v4", "watch_aliases")
    op.create_index("ix_watch_aliases_watch_id", "watch_aliases", ["watch_id"])
    op.create_index("ix_watch_aliases_brand_id", "watch_aliases", ["brand_id"])
    op.create_index("ix_watch_aliases_normalized_alias", "watch_aliases", ["normalized_alias"])
    op.create_index("ix_watch_aliases_alias_type", "watch_aliases", ["alias_type"])


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        _replace_aliases_sqlite("watch_id, normalized_alias", "uq_watch_alias_watch_normalized")
        with op.batch_alter_table("watches") as batch_op:
            batch_op.create_unique_constraint(
                "uq_watch_brand_reference", ["brand_id", "normalized_reference"]
            )
    else:
        op.drop_constraint("uq_watch_alias_brand_normalized", "watch_aliases", type_="unique")
        op.create_unique_constraint(
            "uq_watch_alias_watch_normalized", "watch_aliases", ["watch_id", "normalized_alias"]
        )
        op.create_unique_constraint(
            "uq_watch_brand_reference", "watches", ["brand_id", "normalized_reference"]
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("watches") as batch_op:
            batch_op.drop_constraint("uq_watch_brand_reference", type_="unique")
        _replace_aliases_sqlite("brand_id, normalized_alias", "uq_watch_alias_brand_normalized")
    else:
        op.drop_constraint("uq_watch_brand_reference", "watches", type_="unique")
        op.drop_constraint("uq_watch_alias_watch_normalized", "watch_aliases", type_="unique")
        op.create_unique_constraint(
            "uq_watch_alias_brand_normalized", "watch_aliases", ["brand_id", "normalized_alias"]
        )
