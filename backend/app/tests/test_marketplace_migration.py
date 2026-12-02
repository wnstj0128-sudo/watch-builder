from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.core.config import get_settings
from app.db.base import Base
from app.db.migration_scope import include_migration_object


def test_marketplace_upgrade_and_downgrade_preserve_existing_catalog(tmp_path, monkeypatch):
    target = tmp_path / "migration-test.sqlite3"
    monkeypatch.setenv("DATABASE_BACKEND", "database_url")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + target.as_posix())
    get_settings.cache_clear()
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "f5a7b9c1d234")
    engine = create_engine("sqlite:///" + target.as_posix())
    with engine.begin() as db:
        db.execute(text("INSERT INTO brands (name,slug) VALUES ('migration-test-preserved','migration-test-preserved')"))
    command.upgrade(cfg, "head")
    names = set(inspect(engine).get_table_names())
    assert {"marketplace_listings", "marketplace_search_cache", "marketplace_listing_clicks", "marketplace_provider_state"} <= names
    with engine.connect() as db:
        assert db.execute(text("SELECT name FROM brands")).scalar() == "migration-test-preserved"
    command.downgrade(cfg, "f5a7b9c1d234")
    assert "marketplace_listings" not in inspect(engine).get_table_names()
    with engine.connect() as db:
        assert db.execute(text("SELECT name FROM brands")).scalar() == "migration-test-preserved"
    engine.dispose()
    get_settings.cache_clear()


def test_only_known_external_crawler_tables_are_protected():
    assert not include_migration_object(None, "watchbase_brands", "table", True, None)
    assert not include_migration_object(None, "watchbase_crawl_pages", "table", True, None)
    assert include_migration_object(None, "unexpected_table", "table", True, None)
    assert include_migration_object(None, "marketplace_listings", "table", True, None)


def test_marketplace_model_and_migration_columns_agree(tmp_path, monkeypatch):
    target = tmp_path / "schema-test.sqlite3"
    monkeypatch.setenv("DATABASE_BACKEND", "database_url")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + target.as_posix())
    get_settings.cache_clear()
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine("sqlite:///" + target.as_posix())
    with engine.connect() as db:
        # This migration owns these four tables. Existing SQLite enum-length and
        # constraint differences predate it and are outside this schema change.
        new_tables = {"marketplace_listings", "marketplace_search_cache", "marketplace_listing_clicks", "marketplace_provider_state"}
        def include(object_, name, type_, reflected, compare_to):
            return type_ != "table" or name in new_tables
        differences = compare_metadata(MigrationContext.configure(db, opts={"include_object": include}), Base.metadata)
    assert not differences
    engine.dispose()
    get_settings.cache_clear()
