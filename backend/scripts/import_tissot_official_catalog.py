"""Checkpointed Tissot official catalog importer.

Identity and specifications come only from the official product sitemap and
explicitly labelled manufacturer product-page fields. Imported watches remain
UNVERIFIED/REVIEW_REQUIRED until a separate catalog review promotes them.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, datetime

from sqlalchemy import select

from app.db.session import SessionLocal
from app.importers.normalization import normalize_identifier
from app.importers.watch.providers import TissotOfficialCatalogProvider
from app.models.entities import Brand, ImportBrandJob
from app.models.enums import (
    BrandDataStatus,
    CatalogJobStatus,
    ImportTargetType,
    SourceType,
)
from app.services.import_staging import ImportStagingService


async def collect(limit: int, offset_override: int | None) -> dict:
    provider = TissotOfficialCatalogProvider()
    db = SessionLocal()
    try:
        brand = db.scalar(select(Brand).where(Brand.normalized_name == normalize_identifier("Tissot")))
        if brand is None:
            raise RuntimeError("Tissot must exist in the master brand scope")
        job = db.scalar(select(ImportBrandJob).where(
            ImportBrandJob.brand_id == brand.id,
            ImportBrandJob.provider_name == provider.name,
        ))
        if job is None:
            job = ImportBrandJob(
                brand=brand,
                provider_name=provider.name,
                status=CatalogJobStatus.PENDING,
                checkpoint={},
            )
            db.add(job)
            db.flush()
        offset = offset_override if offset_override is not None else int((job.checkpoint or {}).get("offset", 0))
        checkpoint = {"offset": offset, "limit": limit}
        job.status = CatalogJobStatus.RUNNING
        job.started_at = datetime.now(UTC)
        job.error_message = None
        brand.data_status = BrandDataStatus.CATALOG_STARTED
        db.commit()

        collections, _ = await provider.discover_collections(checkpoint)
        models, next_checkpoint = await provider.discover_models(collections[0], checkpoint)
        rows: list[dict] = []
        failed = 0
        for index, model in enumerate(models):
            try:
                references, _ = await provider.discover_references(model, checkpoint)
                rows.extend(references)
            except Exception:
                failed += 1
            if index + 1 < len(models):
                await asyncio.sleep(provider.capabilities.request_delay_seconds)

        batch = None
        approved = 0
        if rows:
            staging = ImportStagingService(db)
            batch = staging.stage(
                ImportTargetType.WATCH,
                "Tissot official product catalog",
                SourceType.MANUFACTURER,
                rows,
            )
            for item in list(batch.items):
                if item.status.value in {"MATCHED", "REVIEW_REQUIRED"}:
                    staging.approve(
                        item.id,
                        "Exact identity and labelled specifications imported from the official Tissot product page; catalog verification remains UNVERIFIED.",
                    )
                    approved += 1

        job = db.get(ImportBrandJob, job.id)
        job.checkpoint = next_checkpoint
        job.discovered_count += len(models)
        job.imported_count += approved
        job.review_required_count += approved
        job.failed_count += failed
        job.finished_at = datetime.now(UTC)
        job.status = (
            CatalogJobStatus.COMPLETED
            if next_checkpoint.get("offset", 0) >= next_checkpoint.get("total", 0)
            else CatalogJobStatus.PAUSED
        )
        brand.data_status = BrandDataStatus.REVIEW_REQUIRED
        db.commit()
        return {
            "job_id": job.id,
            "batch_id": batch.id if batch else None,
            "offset_before": offset,
            "offset_after": next_checkpoint.get("offset"),
            "catalog_total": next_checkpoint.get("total"),
            "discovered": len(models),
            "parsed": len(rows),
            "promoted_unverified": approved,
            "failed": failed,
        }
    except Exception as exc:
        db.rollback()
        if "job" in locals() and job.id:
            current = db.get(ImportBrandJob, job.id)
            current.status = CatalogJobStatus.FAILED
            current.error_message = str(exc)[:2000]
            current.finished_at = datetime.now(UTC)
            db.commit()
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--offset", type=int)
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 250:
        raise SystemExit("--limit must be between 1 and 250")
    print(json.dumps(asyncio.run(collect(args.limit, args.offset)), indent=2))


if __name__ == "__main__":
    main()
