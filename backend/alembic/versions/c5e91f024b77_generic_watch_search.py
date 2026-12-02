"""generic watch fields and indexed search

Revision ID: c5e91f024b77
Revises: 8c3f2a1d9e10
"""

from alembic import op
import sqlalchemy as sa


revision = "c5e91f024b77"
down_revision = "8c3f2a1d9e10"
branch_labels = None
depends_on = None


def _normalized(value: str | None) -> str | None:
    if not value:
        return None
    return "".join(character for character in value.upper() if character.isalnum())


def upgrade() -> None:
    with op.batch_alter_table("brands") as batch:
        batch.add_column(sa.Column("normalized_name", sa.String(140)))
        batch.create_index("ix_brands_normalized_name", ["normalized_name"])
    with op.batch_alter_table("watches") as batch:
        batch.add_column(sa.Column("collection", sa.String(160)))
        batch.add_column(sa.Column("regional_reference", sa.String(120)))
        batch.add_column(sa.Column("normalized_model_name", sa.String(180)))
        batch.add_column(sa.Column("normalized_reference", sa.String(120)))
        batch.add_column(sa.Column("official_url", sa.String(1000)))
        batch.add_column(sa.Column("discontinued", sa.Boolean()))
        batch.add_column(sa.Column("data_completeness", sa.String(13), nullable=False, server_default="MINIMAL"))
        batch.create_index("ix_watches_collection", ["collection"])
        batch.create_index("ix_watches_regional_reference", ["regional_reference"])
        batch.create_index("ix_watches_normalized_model_name", ["normalized_model_name"])
        batch.create_index("ix_watches_normalized_reference", ["normalized_reference"])
        batch.create_index("ix_watches_data_completeness", ["data_completeness"])
    with op.batch_alter_table("watch_media") as batch:
        batch.add_column(sa.Column("media_role", sa.String(8), nullable=False, server_default="OTHER"))
        batch.create_index("ix_watch_media_media_role", ["media_role"])
    with op.batch_alter_table("watch_specifications") as batch:
        batch.add_column(sa.Column("case_material", sa.String(120)))
        batch.add_column(sa.Column("bezel_type", sa.String(120)))
        batch.add_column(sa.Column("crown_type", sa.String(120)))
        batch.add_column(sa.Column("dial_color", sa.String(80)))
        batch.add_column(sa.Column("strap_type", sa.String(120)))
        batch.add_column(sa.Column("bracelet_type", sa.String(120)))

    connection = op.get_bind()
    brands = connection.execute(sa.text("SELECT id, name FROM brands")).mappings()
    for brand in brands:
        connection.execute(
            sa.text("UPDATE brands SET normalized_name=:value WHERE id=:id"),
            {"value": _normalized(brand["name"]), "id": brand["id"]},
        )
    watches = connection.execute(sa.text("SELECT id, model_name, reference_number FROM watches")).mappings()
    for watch in watches:
        connection.execute(
            sa.text("UPDATE watches SET normalized_model_name=:model, normalized_reference=:reference WHERE id=:id"),
            {"model": _normalized(watch["model_name"]), "reference": _normalized(watch["reference_number"]), "id": watch["id"]},
        )
    connection.execute(sa.text("UPDATE watch_media SET media_role='PRIMARY' WHERE is_primary=1"))


def downgrade() -> None:
    with op.batch_alter_table("watch_specifications") as batch:
        for column in ("bracelet_type", "strap_type", "dial_color", "crown_type", "bezel_type", "case_material"):
            batch.drop_column(column)
    with op.batch_alter_table("watch_media") as batch:
        batch.drop_index("ix_watch_media_media_role")
        batch.drop_column("media_role")
    with op.batch_alter_table("watches") as batch:
        for index in ("ix_watches_data_completeness", "ix_watches_normalized_reference", "ix_watches_normalized_model_name", "ix_watches_regional_reference", "ix_watches_collection"):
            batch.drop_index(index)
        for column in ("data_completeness", "discontinued", "official_url", "normalized_reference", "normalized_model_name", "regional_reference", "collection"):
            batch.drop_column(column)
    with op.batch_alter_table("brands") as batch:
        batch.drop_index("ix_brands_normalized_name")
        batch.drop_column("normalized_name")
