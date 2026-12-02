import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_identifier, normalize_part_number
from app.importers.part import PartImportRecord, PartImporter
from app.importers.watch import WatchImportRecord, WatchImporter
from app.importers.watch.base import WatchSourceInput
from app.models.entities import (
    Brand,
    ImportBatch,
    ImportItem,
    Part,
    Watch,
    WatchAlias,
    WatchDataSource,
)
from app.models.enums import (
    AliasType,
    DataCompleteness,
    ImportBatchStatus,
    IngestionStatus,
    ImportItemStatus,
    ImportTargetType,
    PartCategory,
    PartFitScope,
    PartSubcategory,
    SourceType,
    SourceVerificationStatus,
    VerificationStatus,
)
from app.services.data_budget import DataBudgetService


def _slug(value: str) -> str:
    normalized = "".join(character.lower() if character.isalnum() else " " for character in value)
    return "-".join(normalized.split())


class ImportStagingService:
    """Stages raw rows and promotes only explicit administrator approvals."""

    def __init__(self, db: Session):
        self.db = db

    def stage(
        self,
        target_type: ImportTargetType,
        source: str,
        source_type: SourceType,
        rows: list[dict[str, Any]],
    ) -> ImportBatch:
        # Raw rows are stored in the structured staging table, so account for
        # their encoded size before writing. The multiplier leaves room for
        # indexes and normalization metadata without treating the 50 GB cap as
        # a collection target.
        encoded_size = len(
            json.dumps(rows, ensure_ascii=False, default=str).encode("utf-8")
        )
        DataBudgetService().ensure_capacity(encoded_size * 2)
        batch = ImportBatch(
            target_type=target_type,
            source=source,
            source_type=source_type,
            status=ImportBatchStatus.PROCESSING,
            row_count=len(rows),
        )
        self.db.add(batch)
        self.db.flush()
        for raw in rows:
            item = self._stage_watch(batch, raw) if target_type == ImportTargetType.WATCH else self._stage_part(batch, raw)
            self.db.add(item)
        batch.status = ImportBatchStatus.REVIEW_REQUIRED
        self.db.commit()
        self.db.refresh(batch)
        return batch

    def _stage_watch(self, batch: ImportBatch, raw: dict[str, Any]) -> ImportItem:
        brand = str(raw.get("brand") or "").strip()
        model = str(raw.get("model_name") or "").strip()
        reference = str(raw.get("reference_number") or "").strip()
        item = ImportItem(
            batch_id=batch.id,
            raw_data=raw,
            normalized_brand=normalize_identifier(brand) or None,
            normalized_model=normalize_identifier(model) or None,
            normalized_reference=normalize_identifier(reference) or None,
        )
        if not all((brand, model, reference, raw.get("source_url"))):
            item.status = ImportItemStatus.REJECTED
            item.rejection_reason = "brand, model_name, reference_number and source_url are required"
            return item
        brand_row = self.db.scalar(select(Brand).where(Brand.normalized_name == item.normalized_brand))
        if brand_row:
            candidate = self.db.scalar(select(Watch).where(
                Watch.brand_id == brand_row.id,
                Watch.normalized_reference == item.normalized_reference,
            ))
            if candidate is None:
                candidate_aliases = list(self.db.scalars(select(WatchAlias).where(
                    WatchAlias.brand_id == brand_row.id,
                    WatchAlias.normalized_alias == item.normalized_reference,
                    WatchAlias.alias_type.in_((
                        AliasType.REFERENCE,
                        AliasType.MARKET_REFERENCE,
                        AliasType.LEGACY_REFERENCE,
                    )),
                )).all())
                if len({alias.watch_id for alias in candidate_aliases}) == 1:
                    candidate = candidate_aliases[0].watch
            if candidate:
                item.candidate_watch = candidate
                item.status = ImportItemStatus.MATCHED
                return item
        item.status = ImportItemStatus.REVIEW_REQUIRED
        return item

    def _stage_part(self, batch: ImportBatch, raw: dict[str, Any]) -> ImportItem:
        manufacturer = str(raw.get("manufacturer") or "").strip()
        part_number = str(raw.get("manufacturer_part_number") or "").strip()
        item = ImportItem(batch_id=batch.id, raw_data=raw)
        if manufacturer and part_number:
            item.normalized_part_number = normalize_part_number(manufacturer, part_number)
            item.candidate_part = self.db.scalar(
                select(Part).where(Part.normalized_part_number == item.normalized_part_number)
            )
        elif manufacturer and raw.get("source_url"):
            item.candidate_part = self.db.scalar(
                select(Part).where(
                    Part.manufacturer == manufacturer,
                    Part.official_product_url == str(
                        raw.get("official_product_url") or raw["source_url"]
                    ),
                )
            )
        required = (
            manufacturer,
            str(raw.get("name") or "").strip(),
            raw.get("category"),
            raw.get("source_url"),
        )
        if not all(required):
            item.status = ImportItemStatus.REJECTED
            item.rejection_reason = "manufacturer, name, category and source_url are required"
        else:
            item.status = ImportItemStatus.MATCHED if item.candidate_part else ImportItemStatus.REVIEW_REQUIRED
        return item

    def approve(self, item_id: int, note: str | None = None) -> ImportItem:
        item = self.db.get(ImportItem, item_id)
        if not item:
            raise LookupError("Import item not found")
        if item.status in (ImportItemStatus.APPROVED, ImportItemStatus.REJECTED):
            raise ValueError("Import item is already finalized")
        if item.batch.target_type == ImportTargetType.WATCH:
            self._approve_watch(item)
        else:
            self._approve_part(item)
        item.status = ImportItemStatus.APPROVED
        item.review_note = note
        item.reviewed_at = datetime.now(UTC)
        self._update_batch(item.batch)
        self.db.commit()
        self.db.refresh(item)
        return item

    def _approve_watch(self, item: ImportItem) -> None:
        raw = item.raw_data
        brand = str(raw["brand"])
        model = str(raw["model_name"])
        reference = str(raw["reference_number"])
        aliases = tuple((str(alias), AliasType.SEARCH_ALIAS) for alias in raw.get("aliases", []))
        specifications = raw.get("specifications") or {}
        completeness = raw.get("data_completeness")
        if completeness:
            data_completeness = DataCompleteness(str(completeness))
        elif len([value for value in specifications.values() if value is not None]) >= 5:
            data_completeness = DataCompleteness.CORE_COMPLETE
        elif specifications:
            data_completeness = DataCompleteness.PARTIAL
        else:
            data_completeness = DataCompleteness.MINIMAL
        source_verification = (
            SourceVerificationStatus.OFFICIAL_SOURCE
            if item.batch.source_type in (SourceType.MANUFACTURER, SourceType.OFFICIAL_MEDIA)
            else SourceVerificationStatus.MANUAL_REVIEW
        )
        source_inputs = self._watch_source_inputs(item, source_verification)
        existing_status = (
            item.candidate_watch.verification_status
            if item.candidate_watch is not None
            and item.candidate_watch.verification_status != VerificationStatus.SAMPLE
            else VerificationStatus.UNVERIFIED
        )
        watch = WatchImporter(self.db).import_record(WatchImportRecord(
            brand=brand,
            model_name=model,
            reference_number=reference,
            slug=str(raw.get("slug") or _slug(f"{brand}-{reference}")),
            aliases=aliases,
            collection=raw.get("collection"),
            regional_reference=raw.get("regional_reference"),
            official_url=raw.get("official_url"),
            description=raw.get("description"),
            specifications=specifications,
            movement_manufacturer=raw.get("movement_manufacturer"),
            movement_caliber=raw.get("movement_caliber"),
            movement_type=raw.get("movement_type"),
            sources=source_inputs,
            verification_status=existing_status,
            data_completeness=data_completeness,
        ))
        item.candidate_watch = watch

    @staticmethod
    def _source_value(value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        return str(value)

    def _watch_source_inputs(
        self,
        item: ImportItem,
        verification_status: SourceVerificationStatus,
    ) -> tuple[WatchSourceInput, ...]:
        raw = item.raw_data
        source_url = str(raw["source_url"])
        values: dict[str, Any] = {
            "model_identity": (
                f"{raw['brand']} {raw['model_name']} {raw['reference_number']}"
            ),
        }
        for field in (
            "collection",
            "regional_reference",
            "release_year",
            "discontinued",
            "official_url",
            "movement_manufacturer",
            "movement_caliber",
            "movement_type",
        ):
            if raw.get(field) is not None:
                values[field] = raw[field]
        values.update(
            (field, value)
            for field, value in (raw.get("specifications") or {}).items()
            if value is not None
        )
        return tuple(
            WatchSourceInput(
                field_name=field,
                value=self._source_value(value),
                source_type=item.batch.source_type,
                source_name=item.batch.source,
                source_url=source_url,
                verification_status=verification_status,
            )
            for field, value in values.items()
        )

    def backfill_watch_sources(self, item: ImportItem) -> int:
        """Backfill field-level provenance from a finalized staging item."""
        if item.batch.target_type != ImportTargetType.WATCH or item.candidate_watch is None:
            return 0
        source_verification = (
            SourceVerificationStatus.OFFICIAL_SOURCE
            if item.batch.source_type in (SourceType.MANUFACTURER, SourceType.OFFICIAL_MEDIA)
            else SourceVerificationStatus.MANUAL_REVIEW
        )
        created = 0
        now = datetime.now(UTC)
        for source in self._watch_source_inputs(item, source_verification):
            existing = self.db.scalar(select(WatchDataSource).where(
                WatchDataSource.watch_id == item.candidate_watch_id,
                WatchDataSource.field_name == source.field_name,
                WatchDataSource.source_url == source.source_url,
            ))
            if existing is not None:
                existing.value = source.value
                existing.source_type = source.source_type
                existing.source_name = source.source_name
                existing.verification_status = source.verification_status
                continue
            self.db.add(WatchDataSource(
                watch_id=item.candidate_watch_id,
                field_name=source.field_name,
                value=source.value,
                source_type=source.source_type,
                source_name=source.source_name,
                source_url=source.source_url,
                verification_status=source.verification_status,
                ingestion_status=IngestionStatus.REVIEW_REQUIRED,
                fetched_at=now,
            ))
            created += 1
        self.db.flush()
        return created

    def _approve_part(self, item: ImportItem) -> None:
        if (
            item.candidate_part_id
            and item.candidate_part.verification_status != VerificationStatus.SAMPLE
        ):
            return
        raw = item.raw_data
        part = PartImporter(self.db).import_record(PartImportRecord(
            manufacturer=str(raw["manufacturer"]),
            name=str(raw["name"]),
            manufacturer_part_number=(
                str(raw["manufacturer_part_number"])
                if raw.get("manufacturer_part_number")
                else None
            ),
            category=PartCategory(str(raw["category"])),
            subcategory=PartSubcategory(str(raw["subcategory"])) if raw.get("subcategory") else None,
            fit_scope=PartFitScope(str(raw.get("fit_scope") or PartFitScope.MODEL_SPECIFIC)),
            official_product_url=str(raw.get("official_product_url") or raw["source_url"]),
            source_type=item.batch.source_type,
            source_url=str(raw["source_url"]),
            description=raw.get("description"),
            specifications=raw.get("specifications") or {},
            verified=False,
        ))
        # A matched development sample may only enter the real catalog after
        # this explicit review action. It remains UNVERIFIED until the separate
        # verification/evidence review is completed.
        if part.verification_status == VerificationStatus.SAMPLE:
            part.verification_status = VerificationStatus.UNVERIFIED
        part.source_type = item.batch.source_type
        part.source_url = str(raw["source_url"])
        part.official_product_url = str(
            raw.get("official_product_url") or raw["source_url"]
        )
        item.candidate_part = part

    def reject(self, item_id: int, reason: str | None = None) -> ImportItem:
        item = self.db.get(ImportItem, item_id)
        if not item:
            raise LookupError("Import item not found")
        if item.status == ImportItemStatus.APPROVED:
            raise ValueError("Approved import cannot be rejected")
        item.status = ImportItemStatus.REJECTED
        item.rejection_reason = reason or "Rejected by administrator"
        item.reviewed_at = datetime.now(UTC)
        self._update_batch(item.batch)
        self.db.commit()
        self.db.refresh(item)
        return item

    def _update_batch(self, batch: ImportBatch) -> None:
        self.db.flush()
        counts = dict(self.db.execute(
            select(ImportItem.status, func.count(ImportItem.id))
            .where(ImportItem.batch_id == batch.id)
            .group_by(ImportItem.status)
        ).all())
        batch.success_count = counts.get(ImportItemStatus.APPROVED, 0)
        batch.rejected_count = counts.get(ImportItemStatus.REJECTED, 0)
        finalized = batch.success_count + batch.rejected_count
        batch.status = (
            ImportBatchStatus.COMPLETED
            if finalized == batch.row_count
            else ImportBatchStatus.REVIEW_REQUIRED
        )
