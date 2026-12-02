"""Promote explicitly labelled official values from extra_specs.

This is an idempotent repair for catalog rows imported before the official
providers mapped these labels to first-class WatchSpecification columns.  It
never guesses a value: every promoted value must already exist in an official
manufacturer staging/source record.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.db.session import SessionLocal
from app.models.entities import Brand, Watch, WatchDataSource
from app.models.enums import SourceType


def _number(value: object) -> Decimal | None:
    match = re.search(r"([0-9.]+)", str(value or ""))
    return Decimal(match.group(1)) if match else None


def _official_source(watch: Watch) -> WatchDataSource | None:
    return next(
        (source for source in watch.data_sources if source.source_type == SourceType.MANUFACTURER),
        None,
    )


def _add_source(watch: Watch, field: str, value: object, template: WatchDataSource) -> None:
    if any(
        source.field_name == field and source.source_url == template.source_url
        for source in watch.data_sources
    ):
        return
    watch.data_sources.append(WatchDataSource(
        field_name=field,
        value=json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, (dict, list)) else str(value),
        source_type=template.source_type,
        source_url=template.source_url,
        source_name=template.source_name,
        verification_status=template.verification_status,
        ingestion_status=template.ingestion_status,
        fetched_at=template.fetched_at or datetime.now(UTC),
        verified_at=template.verified_at,
    ))


def _set(watch: Watch, field: str, value: object | None, source: WatchDataSource) -> bool:
    if value is None or watch.specification is None:
        return False
    if getattr(watch.specification, field) is not None:
        return False
    setattr(watch.specification, field, value)
    _add_source(watch, field, value, source)
    return True


def promote() -> dict[str, object]:
    db = SessionLocal()
    changed: Counter[str] = Counter()
    watches_changed = 0
    try:
        watches = db.scalars(
            select(Watch)
            .options(
                joinedload(Watch.brand),
                joinedload(Watch.specification),
                joinedload(Watch.data_sources),
            )
        ).unique().all()
        for watch in watches:
            specification = watch.specification
            source = _official_source(watch)
            if specification is None or source is None:
                continue
            extra = specification.extra_specs or {}
            if not isinstance(extra, dict):
                continue
            brand = watch.brand.canonical_name.casefold()
            before = sum(changed.values())

            if brand == "orient":
                values = {
                    "lug_width_mm": _number(extra.get("Strap Width")),
                    "dial_color": extra.get("Dial Colour"),
                    "buckle_type": extra.get("Buckle"),
                }
                functions = [
                    f"{key}: {extra[key]}"
                    for key in (
                        "Automatic", "Hand-Winding", "Second Hand Halt Mechanism",
                        "Date Indicator", "Day Indicator", "Luminous Light",
                        "Magnetic Resistance", "Other Details",
                    )
                    if extra.get(key)
                ]
                values["functions_text"] = " · ".join(functions) or None
                for field, value in values.items():
                    if _set(watch, field, value, source):
                        changed[field] += 1

            elif brand == "seiko":
                for field, key in (
                    ("strap_type", "Band Material"),
                    ("buckle_type", "Clasp"),
                    ("dial_color", "Dial Color"),
                ):
                    if _set(watch, field, extra.get(key), source):
                        changed[field] += 1
                features = str(extra.get("Features") or "")
                if "unidirectional rotating bezel" in features.casefold() and _set(
                    watch, "bezel_type", "Unidirectional rotating bezel", source
                ):
                    changed["bezel_type"] += 1
                if "screw-down crown" in features.casefold() and _set(
                    watch, "crown_type", "Screw-down crown", source
                ):
                    changed["crown_type"] += 1

            elif brand == "tissot":
                options = str(extra.get("Case options") or "")
                if "anti-clockwise rotating bezel" in options.casefold() and _set(
                    watch, "bezel_type", "Anti-clockwise rotating bezel", source
                ):
                    changed["bezel_type"] += 1
                if "screw-down crown" in options.casefold() and _set(
                    watch, "crown_type", "Screw-down crown", source
                ):
                    changed["crown_type"] += 1

            if sum(changed.values()) > before:
                watches_changed += 1

        db.commit()
        return {
            "watches_examined": len(watches),
            "watches_changed": watches_changed,
            "fields_promoted": dict(sorted(changed.items())),
            "total_promoted": sum(changed.values()),
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print(json.dumps(promote(), ensure_ascii=False, indent=2))
