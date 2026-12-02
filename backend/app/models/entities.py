from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    AliasType,
    AnalyticsEventType,
    AvailabilitySource,
    BrandDataStatus,
    BrandType,
    CatalogJobStatus,
    CompatibilityStatus,
    CompatibilityCandidateStatus,
    DataCompleteness,
    EvidenceType,
    FitType,
    IngestionStatus,
    ImportBatchStatus,
    ImportItemStatus,
    ImportTargetType,
    MappingStatus,
    MediaStatus,
    MediaRole,
    OfferSourceType,
    OfferLifecycleStatus,
    PartCategory,
    PartFitScope,
    PartSubcategory,
    RightsStatus,
    SourceType,
    SourceVerificationStatus,
    StockStatus,
    VerificationMethod,
    VerificationStatus,
    WatchPublicationStatus,
)


JsonType = JSON().with_variant(JSONB(), "postgresql")
# MySQL/InnoDB limits an utf8mb4 index key to 3072 bytes. URL fields that
# participate in unique keys use a narrower MySQL-only representation while
# SQLite/PostgreSQL retain the existing 1000-character capacity.
UniqueUrlType = String(1000).with_variant(String(600), "mysql")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MarketplaceListing(TimestampMixin, Base):
    __tablename__ = "marketplace_listings"
    id: Mapped[int] = mapped_column(primary_key=True)
    marketplace: Mapped[str] = mapped_column(String(24))
    external_product_id: Mapped[str | None] = mapped_column(String(200))
    identity_key: Mapped[str] = mapped_column(String(64))
    part_id: Mapped[int | None] = mapped_column(ForeignKey("parts.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(1000))
    image_url: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(16, 4))
    currency: Mapped[str | None] = mapped_column(String(8))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(16, 4))
    seller: Mapped[str | None] = mapped_column(String(255))
    product_url: Mapped[str | None] = mapped_column(Text)
    affiliate_url: Mapped[str | None] = mapped_column(Text)
    availability: Mapped[str] = mapped_column(String(24), default="UNKNOWN")
    shipping_info: Mapped[dict | None] = mapped_column(JsonType)
    rating: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    review_count: Mapped[int | None] = mapped_column(Integer)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("marketplace", "external_product_id", name="uq_listing_external"),
        UniqueConstraint("marketplace", "identity_key", name="uq_listing_identity"),
        Index("ix_listing_freshness", "marketplace", "last_checked_at"),
    )


class MarketplaceSearchCache(TimestampMixin, Base):
    __tablename__ = "marketplace_search_cache"
    id: Mapped[int] = mapped_column(primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(64), unique=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"))
    part_type: Mapped[str] = mapped_column(String(32))
    marketplace: Mapped[str] = mapped_column(String(24))
    listing_ids: Mapped[list] = mapped_column(JsonType, default=list)
    queries: Mapped[list] = mapped_column(JsonType, default=list)
    status: Mapped[str] = mapped_column(String(32), default="REFRESHING")
    error_code: Mapped[str | None] = mapped_column(String(64))
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    refresh_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_search_watch_type", "watch_id", "part_type", "marketplace"),)


class MarketplaceProviderState(Base):
    __tablename__ = "marketplace_provider_state"
    marketplace: Mapped[str] = mapped_column(String(24), primary_key=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(64))
    last_status: Mapped[str | None] = mapped_column(String(32))
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MarketplaceListingClick(Base):
    __tablename__ = "marketplace_listing_clicks"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int | None] = mapped_column(ForeignKey("watches.id", ondelete="SET NULL"))
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("marketplace_listings.id", ondelete="SET NULL"))
    marketplace: Mapped[str] = mapped_column(String(24))
    part_type: Mapped[str] = mapped_column(String(32))
    purchase_url_type: Mapped[str] = mapped_column(String(12))
    clicked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Brand(TimestampMixin, Base):
    __tablename__ = "brands"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True, index=True)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    country: Mapped[str | None] = mapped_column(String(80))
    normalized_name: Mapped[str | None] = mapped_column(String(140), index=True)
    canonical_name: Mapped[str | None] = mapped_column(String(160), index=True)
    korean_name: Mapped[str | None] = mapped_column(String(160), index=True)
    english_name: Mapped[str | None] = mapped_column(String(160), index=True)
    brand_type: Mapped[BrandType] = mapped_column(
        Enum(BrandType, native_enum=False), default=BrandType.UNKNOWN, index=True
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    data_status: Mapped[BrandDataStatus] = mapped_column(
        Enum(BrandDataStatus, native_enum=False), default=BrandDataStatus.SCOPE_ONLY, index=True
    )
    master_scope: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    catalog_tier: Mapped[int | None] = mapped_column(Integer, index=True)

    watches: Mapped[list["Watch"]] = relationship(back_populates="brand")
    parts: Mapped[list["Part"]] = relationship(back_populates="brand")
    aliases: Mapped[list["BrandAlias"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    media: Mapped[list["BrandMedia"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    catalog_jobs: Mapped[list["ImportBrandJob"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )

    @property
    def primary_logo(self):
        approved = (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
        return next(
            (
                item
                for item in self.media
                if item.is_primary
                and item.rights_status in approved
                and item.image_status == MediaStatus.ACTIVE
            ),
            next(
                (
                    item
                    for item in self.media
                    if item.rights_status in approved
                    and item.image_status == MediaStatus.ACTIVE
                ),
                None,
            ),
        )


class BrandMedia(TimestampMixin, Base):
    __tablename__ = "brand_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True
    )
    logo_url: Mapped[str] = mapped_column(UniqueUrlType)
    logo_dark_url: Mapped[str | None] = mapped_column(String(1000))
    logo_light_url: Mapped[str | None] = mapped_column(String(1000))
    source_url: Mapped[str] = mapped_column(String(1000))
    source_name: Mapped[str] = mapped_column(String(180))
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, native_enum=False), index=True
    )
    rights_status: Mapped[RightsStatus] = mapped_column(
        Enum(RightsStatus, native_enum=False), index=True
    )
    image_status: Mapped[MediaStatus] = mapped_column(
        Enum(MediaStatus, native_enum=False), default=MediaStatus.REVIEW_REQUIRED, index=True
    )
    rights_note: Mapped[str | None] = mapped_column(Text)
    attribution_name: Mapped[str | None] = mapped_column(Text)
    license_name: Mapped[str | None] = mapped_column(String(180))
    license_url: Mapped[str | None] = mapped_column(String(1000))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    brand: Mapped[Brand] = relationship(back_populates="media")
    __table_args__ = (
        UniqueConstraint("brand_id", "logo_url", name="uq_brand_media_logo_url"),
    )


class BrandAlias(TimestampMixin, Base):
    __tablename__ = "brand_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(180))
    normalized_alias: Mapped[str] = mapped_column(String(180), index=True)
    locale: Mapped[str | None] = mapped_column(String(16), index=True)
    review_required: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    brand: Mapped[Brand] = relationship(back_populates="aliases")
    __table_args__ = (
        UniqueConstraint("brand_id", "normalized_alias", name="uq_brand_alias_brand_normalized"),
    )


class ImportBrandJob(TimestampMixin, Base):
    __tablename__ = "import_brand_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True
    )
    provider_name: Mapped[str] = mapped_column(String(160), index=True)
    status: Mapped[CatalogJobStatus] = mapped_column(
        Enum(CatalogJobStatus, native_enum=False), default=CatalogJobStatus.PENDING, index=True
    )
    checkpoint: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    discovered_count: Mapped[int] = mapped_column(Integer, default=0)
    imported_count: Mapped[int] = mapped_column(Integer, default=0)
    review_required_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)
    brand: Mapped[Brand] = relationship(back_populates="catalog_jobs")
    __table_args__ = (
        UniqueConstraint("brand_id", "provider_name", name="uq_import_brand_provider"),
    )


class Movement(Base):
    __tablename__ = "movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    manufacturer: Mapped[str] = mapped_column(String(120), index=True)
    caliber: Mapped[str] = mapped_column(String(80), index=True)
    movement_type: Mapped[str | None] = mapped_column(String(60))
    diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    thickness_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    extra_specs: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    __table_args__ = (UniqueConstraint("manufacturer", "caliber"),)


class WatchFamily(TimestampMixin, Base):
    __tablename__ = "watch_families"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    normalized_name: Mapped[str] = mapped_column(String(180), index=True)
    collection: Mapped[str | None] = mapped_column(String(160), index=True)

    brand: Mapped[Brand] = relationship()
    watches: Mapped[list["Watch"]] = relationship(back_populates="family")
    __table_args__ = (
        UniqueConstraint("brand_id", "normalized_name", name="uq_watch_family_brand_name"),
    )


class Watch(TimestampMixin, Base):
    __tablename__ = "watches"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"), index=True)
    family_id: Mapped[int | None] = mapped_column(ForeignKey("watch_families.id"), index=True)
    variant_name: Mapped[str | None] = mapped_column(String(160), index=True)
    model_name: Mapped[str] = mapped_column(String(160), index=True)
    reference_number: Mapped[str] = mapped_column(String(100), index=True)
    collection: Mapped[str | None] = mapped_column(String(160), index=True)
    regional_reference: Mapped[str | None] = mapped_column(String(120), index=True)
    normalized_model_name: Mapped[str | None] = mapped_column(String(180), index=True)
    normalized_reference: Mapped[str | None] = mapped_column(String(120), index=True)
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    release_year: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String(500))
    official_url: Mapped[str | None] = mapped_column(String(1000))
    discontinued: Mapped[bool | None] = mapped_column(Boolean)
    data_completeness: Mapped[DataCompleteness] = mapped_column(
        Enum(DataCompleteness, native_enum=False), default=DataCompleteness.MINIMAL, index=True
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False), default=VerificationStatus.UNVERIFIED
    )
    publication_status: Mapped[WatchPublicationStatus] = mapped_column(
        Enum(WatchPublicationStatus, native_enum=False),
        default=WatchPublicationStatus.DISCOVERED,
        index=True,
    )
    publishable_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    brand: Mapped[Brand] = relationship(back_populates="watches")
    family: Mapped[WatchFamily | None] = relationship(back_populates="watches")
    specification: Mapped["WatchSpecification | None"] = relationship(
        back_populates="watch", cascade="all, delete-orphan", uselist=False
    )
    compatibilities: Mapped[list["Compatibility"]] = relationship(back_populates="watch")
    aliases: Mapped[list["WatchAlias"]] = relationship(back_populates="watch", cascade="all, delete-orphan")
    media: Mapped[list["WatchMedia"]] = relationship(
        back_populates="watch", cascade="all, delete-orphan", order_by="WatchMedia.sort_order"
    )
    data_sources: Mapped[list["WatchDataSource"]] = relationship(
        back_populates="watch", cascade="all, delete-orphan"
    )

    @property
    def primary_image(self):
        from app.core.config import get_settings
        import re

        settings = get_settings()
        approved = (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
        approved_item = next(
            (item for item in self.media if item.is_primary and item.rights_status in approved),
            next((item for item in self.media if item.rights_status in approved), None),
        )
        if approved_item is not None:
            return approved_item
        if settings.local_allow_review_media and not settings.is_production:
            for item in self.media:
                if not item.is_primary or item.rights_status not in (RightsStatus.REVIEW_REQUIRED, RightsStatus.UNKNOWN):
                    continue
                match = re.search(r"Exactness score=(\d+)", item.rights_note or "")
                if match and int(match.group(1)) >= 7:
                    return item
        return None

    __table_args__ = (
        UniqueConstraint("brand_id", "normalized_reference", name="uq_watch_brand_reference"),
    )


class WatchAlias(TimestampMixin, Base):
    __tablename__ = "watch_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(180))
    normalized_alias: Mapped[str] = mapped_column(String(180), index=True)
    alias_type: Mapped[AliasType] = mapped_column(Enum(AliasType, native_enum=False), index=True)
    watch: Mapped[Watch] = relationship(back_populates="aliases")
    __table_args__ = (
        UniqueConstraint("watch_id", "normalized_alias", name="uq_watch_alias_watch_normalized"),
    )


class WatchMedia(TimestampMixin, Base):
    __tablename__ = "watch_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    media_type: Mapped[str] = mapped_column(String(40), default="IMAGE")
    media_role: Mapped[MediaRole] = mapped_column(
        Enum(MediaRole, native_enum=False), default=MediaRole.OTHER, index=True
    )
    image_url: Mapped[str] = mapped_column(UniqueUrlType)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000))
    medium_url: Mapped[str | None] = mapped_column(String(1000))
    local_path: Mapped[str | None] = mapped_column(String(500))
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType, native_enum=False), index=True)
    source_name: Mapped[str] = mapped_column(String(180))
    source_url: Mapped[str] = mapped_column(UniqueUrlType)
    rights_status: Mapped[RightsStatus] = mapped_column(Enum(RightsStatus, native_enum=False), index=True)
    image_status: Mapped[MediaStatus] = mapped_column(
        Enum(MediaStatus, native_enum=False), default=MediaStatus.REVIEW_REQUIRED, index=True
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    rights_note: Mapped[str | None] = mapped_column(Text)
    # Provider attribution may contain a full structured credit line.
    attribution_name: Mapped[str | None] = mapped_column(Text)
    license_name: Mapped[str | None] = mapped_column(String(180))
    license_url: Mapped[str | None] = mapped_column(String(1000))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    watch: Mapped[Watch] = relationship(back_populates="media")
    __table_args__ = (UniqueConstraint("watch_id", "image_url", name="uq_watch_media_url"),)


class WatchDataSource(TimestampMixin, Base):
    __tablename__ = "watch_data_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    field_name: Mapped[str] = mapped_column(String(120), index=True)
    value: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType, native_enum=False), index=True)
    source_url: Mapped[str] = mapped_column(UniqueUrlType)
    source_name: Mapped[str] = mapped_column(String(180))
    verification_status: Mapped[SourceVerificationStatus] = mapped_column(
        Enum(SourceVerificationStatus, native_enum=False), index=True
    )
    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        Enum(IngestionStatus, native_enum=False), default=IngestionStatus.REVIEW_REQUIRED, index=True
    )
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    watch: Mapped[Watch] = relationship(back_populates="data_sources")
    __table_args__ = (UniqueConstraint("watch_id", "field_name", "source_url", name="uq_watch_field_source"),)


class WatchSpecification(Base):
    __tablename__ = "watch_specifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), unique=True)
    case_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    case_length_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    case_thickness_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    lug_width_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), index=True)
    lug_to_lug_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    movement_id: Mapped[int | None] = mapped_column(ForeignKey("movements.id"))
    movement_description: Mapped[str | None] = mapped_column(String(180))
    power_reserve_hours: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    crystal_type: Mapped[str | None] = mapped_column(String(80))
    case_material: Mapped[str | None] = mapped_column(String(120))
    bezel_type: Mapped[str | None] = mapped_column(String(120))
    bezel_material: Mapped[str | None] = mapped_column(String(120))
    crown_type: Mapped[str | None] = mapped_column(String(120))
    dial_color: Mapped[str | None] = mapped_column(String(80))
    strap_type: Mapped[str | None] = mapped_column(String(120))
    strap_color: Mapped[str | None] = mapped_column(String(80))
    buckle_type: Mapped[str | None] = mapped_column(String(180))
    bracelet_type: Mapped[str | None] = mapped_column(String(120))
    weight_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    functions_text: Mapped[str | None] = mapped_column(Text)
    bezel_outer_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    bezel_inner_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    spring_bar_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    water_resistance_m: Mapped[int | None] = mapped_column(Integer)
    extra_specs: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)

    watch: Mapped[Watch] = relationship(back_populates="specification")
    movement: Mapped[Movement | None] = relationship()


class Part(TimestampMixin, Base):
    __tablename__ = "parts"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id"), index=True)
    name: Mapped[str] = mapped_column(String(180), index=True)
    part_number: Mapped[str | None] = mapped_column(String(100), index=True)
    category: Mapped[PartCategory] = mapped_column(Enum(PartCategory, native_enum=False), index=True)
    subcategory: Mapped[PartSubcategory | None] = mapped_column(
        Enum(PartSubcategory, native_enum=False), index=True
    )
    fit_scope: Mapped[PartFitScope] = mapped_column(
        Enum(PartFitScope, native_enum=False), default=PartFitScope.MODEL_SPECIFIC, index=True
    )
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    manufacturer: Mapped[str | None] = mapped_column(String(180), index=True)
    manufacturer_part_number: Mapped[str | None] = mapped_column(String(120))
    normalized_part_number: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    gtin: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    upc: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    ean: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    official_product_url: Mapped[str | None] = mapped_column(String(1000))
    primary_image_url: Mapped[str | None] = mapped_column(String(1000))
    source_type: Mapped[SourceType | None] = mapped_column(Enum(SourceType, native_enum=False))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False), default=VerificationStatus.UNVERIFIED
    )

    brand: Mapped[Brand | None] = relationship(back_populates="parts")
    specification: Mapped["PartSpecification | None"] = relationship(
        back_populates="part", cascade="all, delete-orphan", uselist=False
    )
    compatibilities: Mapped[list["Compatibility"]] = relationship(back_populates="part")
    offers: Mapped[list["MarketplaceOffer"]] = relationship(back_populates="part")
    variants: Mapped[list["PartVariant"]] = relationship(
        back_populates="part", cascade="all, delete-orphan"
    )
    media: Mapped[list["PartMedia"]] = relationship(
        back_populates="part", cascade="all, delete-orphan", order_by="PartMedia.sort_order"
    )

    @property
    def primary_image(self):
        approved = (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
        return next(
            (item for item in self.media if item.is_primary and item.rights_status in approved),
            next((item for item in self.media if item.rights_status in approved), None),
        )


class PartMedia(TimestampMixin, Base):
    __tablename__ = "part_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), index=True)
    image_url: Mapped[str] = mapped_column(UniqueUrlType)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000))
    medium_url: Mapped[str | None] = mapped_column(String(1000))
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType, native_enum=False), index=True)
    source_url: Mapped[str] = mapped_column(UniqueUrlType)
    source_name: Mapped[str] = mapped_column(String(180))
    rights_status: Mapped[RightsStatus] = mapped_column(Enum(RightsStatus, native_enum=False), index=True)
    image_status: Mapped[MediaStatus] = mapped_column(
        Enum(MediaStatus, native_enum=False), default=MediaStatus.REVIEW_REQUIRED, index=True
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    rights_note: Mapped[str | None] = mapped_column(Text)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    part: Mapped[Part] = relationship(back_populates="media")
    __table_args__ = (UniqueConstraint("part_id", "image_url", name="uq_part_media_url"),)


class PartVariant(TimestampMixin, Base):
    __tablename__ = "part_variants"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(
        ForeignKey("parts.id", ondelete="CASCADE"), index=True
    )
    sku: Mapped[str | None] = mapped_column(String(120), index=True)
    name: Mapped[str | None] = mapped_column(String(180))
    material: Mapped[str | None] = mapped_column(String(80), index=True)
    color: Mapped[str | None] = mapped_column(String(80), index=True)
    end_type: Mapped[str | None] = mapped_column(String(80), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    part: Mapped[Part] = relationship(back_populates="variants")
    offers: Mapped[list["MarketplaceOffer"]] = relationship(back_populates="variant")
    __table_args__ = (
        UniqueConstraint("part_id", "sku", name="uq_part_variant_sku"),
    )


class PartSpecification(Base):
    __tablename__ = "part_specifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), unique=True)
    width_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), index=True)
    outer_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    inner_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    thickness_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    spring_bar_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    material: Mapped[str | None] = mapped_column(String(80), index=True)
    color: Mapped[str | None] = mapped_column(String(80), index=True)
    style: Mapped[str | None] = mapped_column(String(80), index=True)
    bracelet_type: Mapped[str | None] = mapped_column(String(80), index=True)
    shape: Mapped[str | None] = mapped_column(String(80))
    coating: Mapped[str | None] = mapped_column(String(80))
    length_mm: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), index=True)
    shoulder_type: Mapped[str | None] = mapped_column(String(80), index=True)
    coverage_type: Mapped[str | None] = mapped_column(String(80), index=True)
    compatible_watch_model: Mapped[str | None] = mapped_column(String(180), index=True)
    mounting_type: Mapped[str | None] = mapped_column(String(80))
    end_type: Mapped[str | None] = mapped_column(String(80))
    extra_specs: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)

    part: Mapped[Part] = relationship(back_populates="specification")


class Compatibility(TimestampMixin, Base):
    __tablename__ = "compatibilities"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), index=True)
    compatibility_status: Mapped[CompatibilityStatus] = mapped_column(
        Enum(CompatibilityStatus, native_enum=False), index=True
    )
    compatibility_score: Mapped[int] = mapped_column(Integer)
    verification_method: Mapped[VerificationMethod] = mapped_column(
        Enum(VerificationMethod, native_enum=False)
    )
    fit_type: Mapped[FitType] = mapped_column(Enum(FitType, native_enum=False), default=FitType.UNKNOWN)
    notes: Mapped[str | None] = mapped_column(Text)
    evidence_source: Mapped[str | None] = mapped_column(String(500))
    rule_results: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    watch: Mapped[Watch] = relationship(back_populates="compatibilities")
    part: Mapped[Part] = relationship(back_populates="compatibilities")
    evidence: Mapped[list["CompatibilityEvidence"]] = relationship(
        back_populates="compatibility", cascade="all, delete-orphan"
    )
    __table_args__ = (
        UniqueConstraint("watch_id", "part_id"),
        CheckConstraint("compatibility_score >= 0 AND compatibility_score <= 100", name="ck_score_range"),
    )


class CompatibilityEvidence(TimestampMixin, Base):
    __tablename__ = "compatibility_evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    compatibility_id: Mapped[int] = mapped_column(
        ForeignKey("compatibilities.id", ondelete="CASCADE"), index=True
    )
    evidence_type: Mapped[EvidenceType] = mapped_column(Enum(EvidenceType, native_enum=False), index=True)
    source_name: Mapped[str] = mapped_column(String(180))
    source_url: Mapped[str] = mapped_column(UniqueUrlType)
    note: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    compatibility: Mapped[Compatibility] = relationship(back_populates="evidence")
    __table_args__ = (
        UniqueConstraint("compatibility_id", "evidence_type", "source_url", name="uq_compat_evidence"),
    )


class CompatibilityCandidate(TimestampMixin, Base):
    __tablename__ = "compatibility_candidates"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), index=True)
    external_product_id: Mapped[int | None] = mapped_column(
        ForeignKey("external_products.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[CompatibilityCandidateStatus] = mapped_column(
        Enum(CompatibilityCandidateStatus, native_enum=False),
        default=CompatibilityCandidateStatus.DISCOVERED,
        index=True,
    )
    reason: Mapped[str | None] = mapped_column(Text)
    evidence_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    watch: Mapped[Watch] = relationship()
    part: Mapped[Part] = relationship()
    external_product: Mapped["ExternalProduct | None"] = relationship()
    __table_args__ = (
        UniqueConstraint("watch_id", "part_id", "external_product_id", name="uq_compat_candidate"),
    )


class Marketplace(TimestampMixin, Base):
    __tablename__ = "marketplaces"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True, index=True)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    base_url: Mapped[str] = mapped_column(String(500))
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    offers: Mapped[list["MarketplaceOffer"]] = relationship(back_populates="marketplace")
    external_products: Mapped[list["ExternalProduct"]] = relationship(back_populates="marketplace")


class ExternalProduct(TimestampMixin, Base):
    __tablename__ = "external_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    marketplace_id: Mapped[int] = mapped_column(ForeignKey("marketplaces.id"), index=True)
    external_product_id: Mapped[str] = mapped_column(String(180))
    raw_title: Mapped[str] = mapped_column(String(500))
    raw_brand: Mapped[str | None] = mapped_column(String(180))
    raw_model: Mapped[str | None] = mapped_column(String(180))
    raw_specs: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    raw_image_url: Mapped[str | None] = mapped_column(String(1000))
    raw_product_url: Mapped[str] = mapped_column(String(1000))
    mapped_part_id: Mapped[int | None] = mapped_column(ForeignKey("parts.id"), index=True)
    mapping_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    mapping_status: Mapped[MappingStatus] = mapped_column(
        Enum(MappingStatus, native_enum=False), default=MappingStatus.UNMAPPED, index=True
    )
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketplace: Mapped[Marketplace] = relationship(back_populates="external_products")
    mapped_part: Mapped[Part | None] = relationship()
    __table_args__ = (
        UniqueConstraint("marketplace_id", "external_product_id", name="uq_external_market_product"),
    )


class MarketplaceOffer(TimestampMixin, Base):
    __tablename__ = "marketplace_offers"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("part_variants.id", ondelete="SET NULL"), index=True
    )
    marketplace_id: Mapped[int] = mapped_column(ForeignKey("marketplaces.id"), index=True)
    external_product_id: Mapped[str | None] = mapped_column(String(180))
    seller_name: Mapped[str | None] = mapped_column(String(180))
    title: Mapped[str] = mapped_column(String(300))
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="KRW")
    image_url: Mapped[str | None] = mapped_column(String(500))
    product_url: Mapped[str] = mapped_column(String(1000))
    normalized_product_url: Mapped[str | None] = mapped_column(
        UniqueUrlType, unique=True, index=True
    )
    affiliate_url: Mapped[str | None] = mapped_column(String(1000))
    stock_status: Mapped[StockStatus] = mapped_column(Enum(StockStatus, native_enum=False))
    source_type: Mapped[OfferSourceType] = mapped_column(Enum(OfferSourceType, native_enum=False))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    availability_source: Mapped[AvailabilitySource] = mapped_column(
        Enum(AvailabilitySource, native_enum=False), default=AvailabilitySource.UNKNOWN
    )
    availability_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    price_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    url_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lifecycle_status: Mapped[OfferLifecycleStatus] = mapped_column(
        Enum(OfferLifecycleStatus, native_enum=False), default=OfferLifecycleStatus.UNKNOWN, index=True
    )
    market_region: Mapped[str | None] = mapped_column(String(2), index=True)
    ships_to_korea: Mapped[bool | None] = mapped_column(Boolean, index=True)
    domestic_shipping: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    shipping_origin: Mapped[str | None] = mapped_column(String(80), index=True)
    shipping_info: Mapped[str | None] = mapped_column(Text)

    part: Mapped[Part] = relationship(back_populates="offers")
    variant: Mapped[PartVariant | None] = relationship(back_populates="offers")
    marketplace: Mapped[Marketplace] = relationship(back_populates="offers")
    price_history: Mapped[list["OfferPriceHistory"]] = relationship(
        back_populates="offer", cascade="all, delete-orphan"
    )
    media: Mapped[list["MarketplaceOfferMedia"]] = relationship(
        back_populates="offer", cascade="all, delete-orphan", order_by="MarketplaceOfferMedia.sort_order"
    )


class MarketplaceOfferMedia(TimestampMixin, Base):
    __tablename__ = "marketplace_offer_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("marketplace_offers.id", ondelete="CASCADE"), index=True
    )
    image_url: Mapped[str] = mapped_column(UniqueUrlType)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000))
    medium_url: Mapped[str | None] = mapped_column(String(1000))
    source_url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType, native_enum=False), index=True)
    rights_status: Mapped[RightsStatus] = mapped_column(Enum(RightsStatus, native_enum=False), index=True)
    image_status: Mapped[MediaStatus] = mapped_column(
        Enum(MediaStatus, native_enum=False), default=MediaStatus.REVIEW_REQUIRED, index=True
    )
    display_allowed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    cache_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    offer: Mapped[MarketplaceOffer] = relationship(back_populates="media")
    __table_args__ = (
        UniqueConstraint("offer_id", "image_url", name="uq_offer_media_url"),
    )


class OfferPriceHistory(Base):
    __tablename__ = "offer_price_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("marketplace_offers.id", ondelete="CASCADE"), index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    offer: Mapped[MarketplaceOffer] = relationship(back_populates="price_history")
    __table_args__ = (
        UniqueConstraint("offer_id", "price", "currency", "observed_at", name="uq_offer_price_observation"),
    )


class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[AnalyticsEventType] = mapped_column(
        Enum(AnalyticsEventType, native_enum=False), index=True
    )
    anonymous_id: Mapped[str | None] = mapped_column(String(100), index=True)
    watch_id: Mapped[int | None] = mapped_column(ForeignKey("watches.id"))
    part_id: Mapped[int | None] = mapped_column(ForeignKey("parts.id"))
    offer_id: Mapped[int | None] = mapped_column(ForeignKey("marketplace_offers.id"))
    properties: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class ImportBatch(TimestampMixin, Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    target_type: Mapped[ImportTargetType] = mapped_column(
        Enum(ImportTargetType, native_enum=False), index=True
    )
    source: Mapped[str] = mapped_column(String(180))
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType, native_enum=False), index=True)
    status: Mapped[ImportBatchStatus] = mapped_column(
        Enum(ImportBatchStatus, native_enum=False), default=ImportBatchStatus.PENDING, index=True
    )
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["ImportItem"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan"
    )


class ImportItem(TimestampMixin, Base):
    __tablename__ = "import_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id", ondelete="CASCADE"), index=True)
    raw_data: Mapped[dict[str, Any]] = mapped_column(JsonType)
    normalized_brand: Mapped[str | None] = mapped_column(String(180), index=True)
    normalized_model: Mapped[str | None] = mapped_column(String(180), index=True)
    normalized_reference: Mapped[str | None] = mapped_column(String(180), index=True)
    normalized_part_number: Mapped[str | None] = mapped_column(String(180), index=True)
    candidate_watch_id: Mapped[int | None] = mapped_column(ForeignKey("watches.id"), index=True)
    candidate_part_id: Mapped[int | None] = mapped_column(ForeignKey("parts.id"), index=True)
    status: Mapped[ImportItemStatus] = mapped_column(
        Enum(ImportItemStatus, native_enum=False), default=ImportItemStatus.PENDING, index=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    batch: Mapped[ImportBatch] = relationship(back_populates="items")
    candidate_watch: Mapped[Watch | None] = relationship(foreign_keys=[candidate_watch_id])
    candidate_part: Mapped[Part | None] = relationship(foreign_keys=[candidate_part_id])


class MissingWatchDemand(Base):
    __tablename__ = "missing_watch_demands"
    id: Mapped[int] = mapped_column(primary_key=True)
    normalized_query: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    display_query: Mapped[str] = mapped_column(String(100))
    search_count: Mapped[int] = mapped_column(Integer, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class MissingPartDemand(Base):
    __tablename__ = "missing_part_demands"
    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    filter_signature: Mapped[str] = mapped_column(String(300), default="", server_default="")
    view_count: Mapped[int] = mapped_column(Integer, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    __table_args__ = (
        UniqueConstraint("watch_id", "category", "filter_signature", name="uq_missing_part_demand"),
    )


Index("ix_watch_brand_reference", Watch.brand_id, Watch.reference_number)
Index("ix_compat_watch_category", Compatibility.watch_id, Compatibility.compatibility_status)
