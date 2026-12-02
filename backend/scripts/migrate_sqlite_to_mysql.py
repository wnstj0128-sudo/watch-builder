"""Copy the complete Watch Builder SQLite catalog into an empty MySQL database.

The target URL is read from MYSQL_DATABASE_URL so credentials never need to be
passed on the command line. The source SQLite database is never modified.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import ROOT_DIR
from app.db.base import Base
import app.models.entities  # noqa: F401,E402 - register model metadata


DEFAULT_SOURCE = ROOT_DIR / "backend" / "watch_builder.db"
DEFAULT_REPORT = ROOT_DIR / "artifacts" / "mysql-migration-report.json"


def _json_default(value: Any) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _mysql_database_url(url: URL) -> URL:
    if url.get_backend_name() != "mysql":
        raise ValueError("MYSQL_DATABASE_URL must use mysql+pymysql")
    if not url.database:
        raise ValueError("MYSQL_DATABASE_URL must include a database name")
    if url.drivername != "mysql+pymysql":
        raise ValueError("MYSQL_DATABASE_URL must use the mysql+pymysql driver")
    return url


def _target_url_from_environment() -> URL:
    explicit_url = os.getenv("MYSQL_DATABASE_URL", "").strip()
    if explicit_url:
        return _mysql_database_url(make_url(explicit_url))
    user = os.getenv("MYSQL_USER", "").strip()
    if not user:
        raise ValueError(
            "Set MYSQL_USER and MYSQL_PASSWORD in .env (or set MYSQL_DATABASE_URL)."
        )
    return URL.create(
        "mysql+pymysql",
        username=user,
        password=os.getenv("MYSQL_PASSWORD", ""),
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "watch_builder"),
        query={"charset": "utf8mb4"},
    )


def _safe_database_name(name: str) -> str:
    if not name.replace("_", "").isalnum():
        raise ValueError("MySQL database name may contain only letters, numbers, and underscores")
    return name


def _ensure_database(target_url: URL) -> bool:
    database = _safe_database_name(target_url.database or "")
    # Connect through MySQL's built-in catalog because the application
    # database does not exist on the first migration run.
    server_url = target_url.set(database="mysql")
    server_engine = create_engine(server_url, pool_pre_ping=True)
    try:
        with server_engine.begin() as connection:
            existed = connection.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA "
                    "WHERE SCHEMA_NAME = :database"
                ),
                {"database": database},
            ).scalar_one() > 0
            connection.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    # Canonical aliases must preserve SQLite's case/accent
                    # distinction (for example HERMES vs HERMÈS).
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs"
                )
            )
            return not existed
    finally:
        server_engine.dispose()


def _alembic_head() -> str:
    config = Config(str(ROOT_DIR / "backend" / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT_DIR / "backend" / "alembic"))
    heads = ScriptDirectory.from_config(config).get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"Expected one Alembic head, found {heads}")
    return heads[0]


def _assert_empty_target(engine) -> None:
    existing = set(inspect(engine).get_table_names())
    if existing:
        names = ", ".join(sorted(existing)[:8])
        raise RuntimeError(
            "Target MySQL database is not empty; migration stopped without deleting data. "
            f"Existing tables: {names}"
        )


def migrate(source: Path, target_url: URL, report_path: Path) -> dict[str, Any]:
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"SQLite source not found: {source}")

    target_url = _mysql_database_url(target_url)
    created_database = _ensure_database(target_url)
    source_engine = create_engine(f"sqlite:///{source.as_posix()}")
    target_engine = create_engine(target_url, pool_pre_ping=True)

    backup = source.with_name(f"{source.stem}.pre-mysql{source.suffix}")
    shutil.copy2(source, backup)

    try:
        _assert_empty_target(target_engine)
        Base.metadata.create_all(target_engine)

        copied: dict[str, int] = {}
        with source_engine.connect() as source_connection, target_engine.begin() as target_connection:
            target_connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
            try:
                for table in Base.metadata.sorted_tables:
                    rows = list(source_connection.execute(select(table)).mappings())
                    if rows:
                        for offset in range(0, len(rows), 500):
                            target_connection.execute(table.insert(), rows[offset : offset + 500])
                    copied[table.name] = len(rows)
            finally:
                target_connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))

            target_connection.execute(
                text(
                    "CREATE TABLE alembic_version ("
                    "version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
                )
            )
            target_connection.execute(
                text("INSERT INTO alembic_version (version_num) VALUES (:head)"),
                {"head": _alembic_head()},
            )

        verified: dict[str, dict[str, int]] = {}
        with source_engine.connect() as source_connection, target_engine.connect() as target_connection:
            for table in Base.metadata.sorted_tables:
                source_count = source_connection.execute(
                    select(text("COUNT(*)")).select_from(table)
                ).scalar_one()
                target_count = target_connection.execute(
                    select(text("COUNT(*)")).select_from(table)
                ).scalar_one()
                if source_count != target_count:
                    raise RuntimeError(
                        f"Row-count mismatch for {table.name}: SQLite={source_count}, MySQL={target_count}"
                    )
                verified[table.name] = {"sqlite": source_count, "mysql": target_count}

        report = {
            "status": "PASS",
            "source": str(source),
            "backup": str(backup),
            "target": target_url.render_as_string(hide_password=True),
            "database_created": created_database,
            "alembic_head": _alembic_head(),
            "tables": verified,
            "total_rows": sum(item["mysql"] for item in verified.values()),
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=_json_default),
            encoding="utf-8",
        )
        return report
    finally:
        source_engine.dispose()
        target_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    load_dotenv(ROOT_DIR / ".env")
    load_dotenv(ROOT_DIR / "backend" / ".env", override=True)
    try:
        target_url = _target_url_from_environment()
    except ValueError as error:
        raise SystemExit(str(error)) from error
    try:
        report = migrate(args.source, target_url, args.report)
    except OperationalError as error:
        original = getattr(error, "orig", error)
        raise SystemExit(f"MySQL connection failed: {original}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
