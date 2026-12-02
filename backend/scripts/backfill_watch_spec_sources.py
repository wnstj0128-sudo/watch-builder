"""Backfill field-level provenance from approved official watch staging rows."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.session import SessionLocal
from app.models.entities import ImportItem
from app.models.enums import ImportItemStatus, ImportTargetType, SourceType
from app.services.import_staging import ImportStagingService


def main() -> None:
    db = SessionLocal()
    try:
        items = list(db.scalars(
            select(ImportItem)
            .options(selectinload(ImportItem.batch), selectinload(ImportItem.candidate_watch))
            .where(
                ImportItem.status == ImportItemStatus.APPROVED,
                ImportItem.candidate_watch_id.is_not(None),
            )
            .order_by(ImportItem.id)
        ).all())
        service = ImportStagingService(db)
        candidates = 0
        created = 0
        for item in items:
            if (
                item.batch.target_type == ImportTargetType.WATCH
                and item.batch.source_type in (SourceType.MANUFACTURER, SourceType.OFFICIAL_MEDIA)
            ):
                candidates += 1
                created += service.backfill_watch_sources(item)
        db.commit()
        print(json.dumps({"staging_items": candidates, "sources_created": created}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
