"""Production import, demand, category filters and brand-scoped aliases.

Revision ID: d7a4b6c8e210
Revises: c5e91f024b77
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision = "d7a4b6c8e210"
down_revision = "c5e91f024b77"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _replace_alias_table_sqlite() -> None:
    op.execute("""
        CREATE TABLE watch_aliases_v3 (
            id INTEGER NOT NULL PRIMARY KEY,
            watch_id INTEGER NOT NULL REFERENCES watches(id) ON DELETE CASCADE,
            brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
            alias VARCHAR(180) NOT NULL,
            normalized_alias VARCHAR(180) NOT NULL,
            alias_type VARCHAR(18) NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
            CONSTRAINT uq_watch_alias_brand_normalized UNIQUE (brand_id, normalized_alias)
        )
    """)
    op.execute("""
        INSERT INTO watch_aliases_v3
            (id, watch_id, brand_id, alias, normalized_alias, alias_type, created_at, updated_at)
        SELECT a.id, a.watch_id, w.brand_id, a.alias, a.normalized_alias,
               a.alias_type, a.created_at, a.updated_at
        FROM watch_aliases a JOIN watches w ON w.id = a.watch_id
    """)
    op.drop_table("watch_aliases")
    op.rename_table("watch_aliases_v3", "watch_aliases")
    op.create_index("ix_watch_aliases_watch_id", "watch_aliases", ["watch_id"])
    op.create_index("ix_watch_aliases_brand_id", "watch_aliases", ["brand_id"])
    op.create_index("ix_watch_aliases_normalized_alias", "watch_aliases", ["normalized_alias"])
    op.create_index("ix_watch_aliases_alias_type", "watch_aliases", ["alias_type"])


def _scope_aliases_postgresql() -> None:
    op.drop_index("ix_watch_aliases_normalized_alias", table_name="watch_aliases")
    op.add_column("watch_aliases", sa.Column("brand_id", sa.Integer(), nullable=True))
    op.execute("""
        UPDATE watch_aliases AS a
        SET brand_id = w.brand_id
        FROM watches AS w
        WHERE w.id = a.watch_id
    """)
    connection = op.get_bind()
    constraints = sa.inspect(connection).get_unique_constraints("watch_aliases")
    for constraint in constraints:
        if constraint.get("column_names") == ["normalized_alias"] and constraint.get("name"):
            op.drop_constraint(constraint["name"], "watch_aliases", type_="unique")
    op.alter_column("watch_aliases", "brand_id", nullable=False)
    op.create_foreign_key(
        "fk_watch_alias_brand", "watch_aliases", "brands", ["brand_id"], ["id"], ondelete="CASCADE"
    )
    op.create_unique_constraint(
        "uq_watch_alias_brand_normalized", "watch_aliases", ["brand_id", "normalized_alias"]
    )
    op.create_index("ix_watch_aliases_brand_id", "watch_aliases", ["brand_id"])
    op.create_index("ix_watch_aliases_normalized_alias", "watch_aliases", ["normalized_alias"])


def upgrade() -> None:
    op.create_table(
        "watch_families",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=False),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("normalized_name", sa.String(180), nullable=False),
        sa.Column("collection", sa.String(160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("brand_id", "normalized_name", name="uq_watch_family_brand_name"),
    )
    op.create_index("ix_watch_families_brand_id", "watch_families", ["brand_id"])
    op.create_index("ix_watch_families_normalized_name", "watch_families", ["normalized_name"])
    op.create_index("ix_watch_families_collection", "watch_families", ["collection"])
    op.add_column("watches", sa.Column("family_id", sa.Integer(), nullable=True))
    op.add_column("watches", sa.Column("variant_name", sa.String(160), nullable=True))
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("watches") as batch_op:
            batch_op.create_foreign_key(
                "fk_watch_family", "watch_families", ["family_id"], ["id"]
            )
    else:
        op.create_foreign_key("fk_watch_family", "watches", "watch_families", ["family_id"], ["id"])
    op.create_index("ix_watches_family_id", "watches", ["family_id"])
    op.create_index("ix_watches_variant_name", "watches", ["variant_name"])

    if op.get_bind().dialect.name == "sqlite":
        _replace_alias_table_sqlite()
    else:
        _scope_aliases_postgresql()

    op.add_column("watch_media", sa.Column("medium_url", sa.String(1000), nullable=True))
    op.add_column("part_media", sa.Column("medium_url", sa.String(1000), nullable=True))
    op.add_column("parts", sa.Column("subcategory", sa.String(20), nullable=True))
    op.add_column(
        "parts",
        sa.Column("fit_scope", sa.String(20), nullable=False, server_default="MODEL_SPECIFIC"),
    )
    op.create_index("ix_parts_subcategory", "parts", ["subcategory"])
    op.create_index("ix_parts_fit_scope", "parts", ["fit_scope"])
    op.add_column("part_specifications", sa.Column("color", sa.String(80), nullable=True))
    op.add_column("part_specifications", sa.Column("style", sa.String(80), nullable=True))
    op.add_column("part_specifications", sa.Column("bracelet_type", sa.String(80), nullable=True))
    op.add_column("part_specifications", sa.Column("shape", sa.String(80), nullable=True))
    op.add_column("part_specifications", sa.Column("coating", sa.String(80), nullable=True))
    op.create_index("ix_part_specifications_color", "part_specifications", ["color"])
    op.create_index("ix_part_specifications_style", "part_specifications", ["style"])
    op.create_index("ix_part_specifications_bracelet_type", "part_specifications", ["bracelet_type"])

    op.create_table(
        "import_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("target_type", sa.String(5), nullable=False),
        sa.Column("source", sa.String(180), nullable=False),
        sa.Column("source_type", sa.String(18), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    for column in ("target_type", "source_type", "status"):
        op.create_index(f"ix_import_batches_{column}", "import_batches", [column])
    op.create_table(
        "import_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("import_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_data", sa.JSON(), nullable=False),
        sa.Column("normalized_brand", sa.String(180), nullable=True),
        sa.Column("normalized_model", sa.String(180), nullable=True),
        sa.Column("normalized_reference", sa.String(180), nullable=True),
        sa.Column("normalized_part_number", sa.String(180), nullable=True),
        sa.Column("candidate_watch_id", sa.Integer(), sa.ForeignKey("watches.id"), nullable=True),
        sa.Column("candidate_part_id", sa.Integer(), sa.ForeignKey("parts.id"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    for column in (
        "batch_id", "normalized_brand", "normalized_model", "normalized_reference",
        "normalized_part_number", "candidate_watch_id", "candidate_part_id", "status",
    ):
        op.create_index(f"ix_import_items_{column}", "import_items", [column])

    op.create_table(
        "missing_watch_demands",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("normalized_query", sa.String(100), nullable=False, unique=True),
        sa.Column("display_query", sa.String(100), nullable=False),
        sa.Column("search_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_missing_watch_demands_normalized_query", "missing_watch_demands", ["normalized_query"])
    op.create_index("ix_missing_watch_demands_last_seen_at", "missing_watch_demands", ["last_seen_at"])
    op.create_table(
        "missing_part_demands",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_id", sa.Integer(), sa.ForeignKey("watches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("filter_signature", sa.String(300), nullable=False, server_default=""),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("watch_id", "category", "filter_signature", name="uq_missing_part_demand"),
    )
    op.create_index("ix_missing_part_demands_watch_id", "missing_part_demands", ["watch_id"])
    op.create_index("ix_missing_part_demands_category", "missing_part_demands", ["category"])
    op.create_index("ix_missing_part_demands_last_seen_at", "missing_part_demands", ["last_seen_at"])


def downgrade() -> None:
    op.drop_table("missing_part_demands")
    op.drop_table("missing_watch_demands")
    op.drop_table("import_items")
    op.drop_table("import_batches")
    for column in ("bracelet_type", "style", "color"):
        op.drop_index(f"ix_part_specifications_{column}", table_name="part_specifications")
    for column in ("coating", "shape", "bracelet_type", "style", "color"):
        op.drop_column("part_specifications", column)
    op.drop_index("ix_parts_fit_scope", table_name="parts")
    op.drop_index("ix_parts_subcategory", table_name="parts")
    op.drop_column("parts", "fit_scope")
    op.drop_column("parts", "subcategory")
    op.drop_column("part_media", "medium_url")
    op.drop_column("watch_media", "medium_url")
    # Brand-scoped aliases cannot always be losslessly converted back to a
    # global unique constraint, so the safer scoped schema is retained.
    op.drop_index("ix_watches_variant_name", table_name="watches")
    op.drop_index("ix_watches_family_id", table_name="watches")
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("watches") as batch_op:
            batch_op.drop_constraint("fk_watch_family", type_="foreignkey")
    else:
        op.drop_constraint("fk_watch_family", "watches", type_="foreignkey")
    op.drop_column("watches", "variant_name")
    op.drop_column("watches", "family_id")
    op.drop_table("watch_families")
