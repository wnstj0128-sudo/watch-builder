from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_identifier
from app.models.entities import Brand, Movement, Watch, WatchAlias, WatchDataSource, WatchMedia, WatchSpecification
from app.models.enums import (
    AliasType,
    DataCompleteness,
    IngestionStatus,
    MediaStatus,
    RightsStatus,
    MediaRole,
    SourceType,
    SourceVerificationStatus,
    VerificationStatus,
)


@dataclass(frozen=True)
class WatchMediaInput:
    image_url: str
    source_type: SourceType
    source_name: str
    source_url: str
    rights_status: RightsStatus
    thumbnail_url: str | None = None
    medium_url: str | None = None
    attribution_name: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    rights_note: str | None = None
    is_primary: bool = False
    width: int | None = None
    height: int | None = None
    media_role: MediaRole = MediaRole.OTHER


@dataclass(frozen=True)
class WatchSourceInput:
    field_name: str
    value: str
    source_type: SourceType
    source_name: str
    source_url: str
    verification_status: SourceVerificationStatus


@dataclass(frozen=True)
class WatchImportRecord:
    brand: str
    model_name: str
    reference_number: str
    slug: str
    aliases: tuple[tuple[str, AliasType], ...] = ()
    description: str | None = None
    release_year: int | None = None
    specifications: dict[str, Decimal | int | str | dict | None] = field(default_factory=dict)
    media: tuple[WatchMediaInput, ...] = ()
    sources: tuple[WatchSourceInput, ...] = ()
    verified: bool = False
    verification_status: VerificationStatus | None = None
    collection: str | None = None
    regional_reference: str | None = None
    official_url: str | None = None
    discontinued: bool | None = None
    data_completeness: DataCompleteness = DataCompleteness.MINIMAL
    movement_manufacturer: str | None = None
    movement_caliber: str | None = None
    movement_type: str | None = None


class WatchImporter:
    """Idempotent importer. Automated input remains review-required by default."""

    def __init__(self, db: Session):
        self.db = db

    def import_record(self, record: WatchImportRecord) -> Watch:
        brand = self.db.scalar(select(Brand).where(Brand.name.ilike(record.brand)))
        if brand is None:
            brand = Brand(
                name=record.brand.upper(), slug=record.brand.lower().replace(" ", "-"),
                normalized_name=normalize_identifier(record.brand),
                canonical_name=record.brand,
                english_name=record.brand,
            )
            self.db.add(brand)
            self.db.flush()
        elif not brand.normalized_name:
            brand.normalized_name = normalize_identifier(brand.name)

        normalized_reference = normalize_identifier(record.reference_number)
        reference_candidates = {normalized_reference}
        reference_candidates.update(
            normalize_identifier(alias)
            for alias, alias_type in record.aliases
            if alias_type in {
                AliasType.REFERENCE,
                AliasType.MARKET_REFERENCE,
                AliasType.LEGACY_REFERENCE,
            }
        )
        existing = self.db.scalar(
            select(WatchAlias)
            .where(
                WatchAlias.brand_id == brand.id,
                WatchAlias.normalized_alias.in_(reference_candidates),
                WatchAlias.alias_type.in_((
                    AliasType.REFERENCE,
                    AliasType.MARKET_REFERENCE,
                    AliasType.LEGACY_REFERENCE,
                )),
            )
            .limit(1)
        )
        watch = existing.watch if existing else self.db.scalar(
            select(Watch).where(
                Watch.brand_id == brand.id,
                Watch.normalized_reference == normalized_reference,
            )
        )
        if watch is None:
            watch = self.db.scalar(select(Watch).where(Watch.slug == record.slug))
        if watch is None:
            watch = Watch(
                brand=brand,
                model_name=record.model_name,
                reference_number=record.reference_number,
                normalized_model_name=normalize_identifier(record.model_name),
                normalized_reference=normalize_identifier(record.reference_number),
                collection=record.collection,
                regional_reference=record.regional_reference,
                slug=record.slug,
                description=record.description,
                release_year=record.release_year,
                official_url=record.official_url,
                discontinued=record.discontinued,
                data_completeness=record.data_completeness,
                verification_status=record.verification_status or (
                    VerificationStatus.VERIFIED if record.verified else VerificationStatus.UNVERIFIED
                ),
            )
            self.db.add(watch)
            self.db.flush()
        elif watch.model_name != record.model_name and watch.slug != record.slug:
            raise ValueError(f"Alias collision for {record.reference_number}: watch {watch.id}")
        else:
            watch.model_name = record.model_name
            watch.reference_number = record.reference_number
            watch.normalized_model_name = normalize_identifier(record.model_name)
            watch.normalized_reference = normalize_identifier(record.reference_number)
            watch.collection = record.collection or watch.collection
            watch.regional_reference = record.regional_reference or watch.regional_reference
            watch.official_url = record.official_url or watch.official_url
            watch.discontinued = record.discontinued if record.discontinued is not None else watch.discontinued
            watch.data_completeness = record.data_completeness
            watch.description = record.description or watch.description
            watch.release_year = record.release_year or watch.release_year
            watch.verification_status = record.verification_status or (
                VerificationStatus.VERIFIED if record.verified else VerificationStatus.UNVERIFIED
            )

        alias_inputs = (
            (record.model_name, AliasType.MODEL),
            (record.reference_number, AliasType.REFERENCE),
            *record.aliases,
        )
        seen_aliases: set[str] = set()
        for alias, alias_type in alias_inputs:
            normalized = normalize_identifier(alias)
            if normalized in seen_aliases:
                continue
            seen_aliases.add(normalized)
            item = self.db.scalar(
                select(WatchAlias).where(
                    WatchAlias.watch_id == watch.id,
                    WatchAlias.normalized_alias == normalized,
                )
            )
            if item is None:
                self.db.add(WatchAlias(
                    watch=watch,
                    brand_id=brand.id,
                    alias=alias,
                    normalized_alias=normalized,
                    alias_type=alias_type,
                ))

        if record.specifications:
            if watch.specification is None:
                watch.specification = WatchSpecification()
            for key, value in record.specifications.items():
                if not hasattr(watch.specification, key):
                    raise ValueError(f"Unknown watch specification field: {key}")
                setattr(watch.specification, key, value)
        if record.movement_manufacturer and record.movement_caliber:
            if watch.specification is None:
                watch.specification = WatchSpecification()
            movement = self.db.scalar(select(Movement).where(
                Movement.manufacturer == record.movement_manufacturer,
                Movement.caliber == record.movement_caliber,
            ))
            if movement is None:
                movement = Movement(
                    manufacturer=record.movement_manufacturer,
                    caliber=record.movement_caliber,
                    movement_type=record.movement_type,
                )
                self.db.add(movement)
                self.db.flush()
            watch.specification.movement = movement

        now = datetime.now(UTC)
        for source in record.sources:
            item = self.db.scalar(select(WatchDataSource).where(
                WatchDataSource.watch_id == watch.id,
                WatchDataSource.field_name == source.field_name,
                WatchDataSource.source_url == source.source_url,
            ))
            if item is None:
                self.db.add(WatchDataSource(
                    watch=watch, field_name=source.field_name, value=source.value,
                    source_type=source.source_type, source_name=source.source_name, source_url=source.source_url,
                    verification_status=source.verification_status,
                    ingestion_status=IngestionStatus.VERIFIED if record.verified else IngestionStatus.REVIEW_REQUIRED,
                    fetched_at=now, verified_at=now if record.verified else None,
                ))

        for media in record.media:
            item = self.db.scalar(select(WatchMedia).where(
                WatchMedia.watch_id == watch.id, WatchMedia.image_url == media.image_url
            ))
            if item is None:
                self.db.add(WatchMedia(
                    watch=watch, image_url=media.image_url, thumbnail_url=media.thumbnail_url,
                    medium_url=media.medium_url,
                    source_type=media.source_type, source_name=media.source_name, source_url=media.source_url,
                    rights_status=media.rights_status, rights_note=media.rights_note,
                    image_status=(
                        MediaStatus.ACTIVE
                        if media.rights_status in (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
                        else MediaStatus.REVIEW_REQUIRED
                    ),
                    attribution_name=media.attribution_name, license_name=media.license_name,
                    license_url=media.license_url, is_primary=media.is_primary,
                    width=media.width, height=media.height, verified_at=now if media.rights_status == RightsStatus.APPROVED else None,
                    media_role=media.media_role,
                ))
            else:
                # Import jobs are intentionally idempotent, but reviewed media
                # metadata (for example a corrected CDN thumbnail URL) must be
                # able to replace stale values on an existing canonical image.
                item.thumbnail_url = media.thumbnail_url
                item.medium_url = media.medium_url
                item.source_type = media.source_type
                item.source_name = media.source_name
                item.source_url = media.source_url
                item.rights_status = media.rights_status
                item.rights_note = media.rights_note
                item.image_status = (
                    MediaStatus.ACTIVE
                    if media.rights_status in (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
                    else MediaStatus.REVIEW_REQUIRED
                )
                item.attribution_name = media.attribution_name
                item.license_name = media.license_name
                item.license_url = media.license_url
                item.is_primary = media.is_primary
                item.width = media.width
                item.height = media.height
                item.media_role = media.media_role
                item.verified_at = (
                    now
                    if media.rights_status in (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
                    else None
                )
        try:
            self.db.flush()
        except IntegrityError as exc:
            raise ValueError("Duplicate watch or alias") from exc
        from app.services.publication import CatalogPublicationService

        CatalogPublicationService(self.db).refresh_watch(watch)
        return watch
