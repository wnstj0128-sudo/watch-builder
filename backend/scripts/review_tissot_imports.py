"""Reject non-watch accessories accidentally present in Tissot's product sitemap."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.db.session import SessionLocal
from app.models.entities import Compatibility, ImportBrandJob, ImportItem
from app.models.enums import ImportItemStatus
from app.services.import_staging import ImportStagingService


def _is_accessory(item: ImportItem) -> bool:
    specifications = item.raw_data.get("specifications") or {}
    extra = specifications.get("extra_specs") or {}
    return not extra.get("Movement") and not specifications.get("movement_description")


def run(*, apply: bool) -> dict[str, int]:
    db = SessionLocal()
    try:
        items = list(db.scalars(
            select(ImportItem)
            .join(ImportItem.batch)
            .options(selectinload(ImportItem.batch), selectinload(ImportItem.candidate_watch))
            .where(
                ImportItem.status == ImportItemStatus.APPROVED,
                ImportItem.batch.has(source="Tissot official product catalog"),
            )
            .order_by(ImportItem.id)
        ).all())
        candidates = [item for item in items if _is_accessory(item)]
        deleted = 0
        rejected = 0
        batches = set()
        if apply:
            for item in candidates:
                watch = item.candidate_watch
                batches.add(item.batch_id)
                item.status = ImportItemStatus.REJECTED
                item.rejection_reason = "Official sitemap item is an accessory without a watch movement"
                item.reviewed_at = datetime.now(UTC)
                item.candidate_watch = None
                rejected += 1
                if watch is None:
                    continue
                other_items = db.scalar(select(func.count()).select_from(ImportItem).where(
                    ImportItem.candidate_watch_id == watch.id,
                    ImportItem.id != item.id,
                ))
                compatibility_count = db.scalar(select(func.count()).select_from(Compatibility).where(
                    Compatibility.watch_id == watch.id
                ))
                if other_items == 0 and compatibility_count == 0:
                    db.delete(watch)
                    deleted += 1
            db.flush()
            service = ImportStagingService(db)
            for batch_id in batches:
                service._update_batch(db.get(type(items[0].batch), batch_id))
            job = db.scalar(select(ImportBrandJob).where(
                ImportBrandJob.provider_name == "TissotOfficialCatalogProvider"
            ))
            if job is not None:
                approved_count = db.scalar(
                    select(func.count()).select_from(ImportItem).where(
                        ImportItem.batch.has(source="Tissot official product catalog"),
                        ImportItem.status == ImportItemStatus.APPROVED,
                    )
                )
                job.imported_count = approved_count
                job.review_required_count = approved_count
            db.commit()
        return {"candidates": len(candidates), "rejected": rejected, "watches_deleted": deleted}
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(apply=args.apply), indent=2))


if __name__ == "__main__":
    main()
