from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, computed_field, field_validator, model_validator

from app.models.enums import (
    AvailabilitySource,
    CompatibilityStatus,
    FitType,
    OfferSourceType,
    PartCategory,
    PartFitScope,
    PartSubcategory,
    StockStatus,
    VerificationMethod,
    VerificationStatus,
    EvidenceType,
    OfferLifecycleStatus,
    RightsStatus,
    SourceType,
    DataCompleteness,
    MediaRole,
    MediaStatus,
    BrandDataStatus,
    BrandType,
    WatchPublicationStatus,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BrandMediaRead(ORMModel):
    id: int
    logo_url: str
    logo_dark_url: str | None = None
    logo_light_url: str | None = None
    source_url: str
    source_name: str
    source_type: SourceType
    rights_status: RightsStatus
    image_status: MediaStatus = MediaStatus.ACTIVE
    attribution_name: str | None = None
    license_name: str | None = None
    license_url: str | None = None


class BrandRead(ORMModel):
    id: int
    name: str
    slug: str
    logo_url: str | None = None
    country: str | None = None
    canonical_name: str | None = None
    korean_name: str | None = None
    english_name: str | None = None
    brand_type: BrandType = BrandType.UNKNOWN
    active: bool = True
    data_status: BrandDataStatus = BrandDataStatus.SCOPE_ONLY
    master_scope: bool = False
    catalog_tier: int | None = None
    primary_logo: BrandMediaRead | None = None


class MovementRead(ORMModel):
    id: int
    manufacturer: str
    caliber: str
    movement_type: str | None = None
    diameter_mm: Decimal | None = None
    thickness_mm: Decimal | None = None
    extra_specs: dict[str, Any] = Field(default_factory=dict)


class WatchSpecificationRead(ORMModel):
    case_diameter_mm: Decimal | None = None
    case_length_mm: Decimal | None = None
    case_thickness_mm: Decimal | None = None
    lug_width_mm: Decimal | None = None
    lug_to_lug_mm: Decimal | None = None
    crystal_type: str | None = None
    bezel_outer_diameter_mm: Decimal | None = None
    bezel_inner_diameter_mm: Decimal | None = None
    spring_bar_diameter_mm: Decimal | None = None
    water_resistance_m: int | None = None
    extra_specs: dict[str, Any] = Field(default_factory=dict)
    movement: MovementRead | None = None
    movement_description: str | None = None
    power_reserve_hours: Decimal | None = None
    case_material: str | None = None
    bezel_type: str | None = None
    bezel_material: str | None = None
    crown_type: str | None = None
    dial_color: str | None = None
    strap_type: str | None = None
    strap_color: str | None = None
    buckle_type: str | None = None
    bracelet_type: str | None = None
    weight_g: Decimal | None = None
    functions_text: str | None = None


class MediaRead(ORMModel):
    id: int
    image_url: str
    thumbnail_url: str | None = None
    medium_url: str | None = None
    source_type: SourceType
    source_name: str
    source_url: str
    rights_status: RightsStatus
    attribution_name: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    width: int | None = None
    height: int | None = None
    media_role: MediaRole
    image_status: MediaStatus = MediaStatus.ACTIVE
    display_allowed: bool = True
    cache_allowed: bool = True


class WatchSummary(ORMModel):
    id: int
    model_name: str
    reference_number: str
    slug: str
    image_url: str | None = None
    verification_status: VerificationStatus
    brand: BrandRead
    specification: WatchSpecificationRead | None = None
    primary_image: MediaRead | None = None
    collection: str | None = None
    regional_reference: str | None = None
    data_completeness: DataCompleteness
    publication_status: WatchPublicationStatus = WatchPublicationStatus.DISCOVERED

    @model_validator(mode="after")
    def hide_unreviewed_legacy_image(self):
        if self.primary_image is None:
            self.image_url = None
        return self


class WatchDetail(WatchSummary):
    description: str | None = None
    release_year: int | None = None
    created_at: datetime
    updated_at: datetime
    compatible_part_counts: dict[str, int] = Field(default_factory=dict)
    official_url: str | None = None
    discontinued: bool | None = None
    approved_media: list[MediaRead] = Field(default_factory=list)


class WatchSuggestion(BaseModel):
    id: int
    brand: str
    model_name: str
    reference_number: str
    thumbnail_url: str | None = None
    brand_logo_url: str | None = None
    verification_status: VerificationStatus


class PartSpecificationRead(ORMModel):
    width_mm: Decimal | None = None
    outer_diameter_mm: Decimal | None = None
    inner_diameter_mm: Decimal | None = None
    thickness_mm: Decimal | None = None
    spring_bar_diameter_mm: Decimal | None = None
    material: str | None = None
    color: str | None = None
    style: str | None = None
    bracelet_type: str | None = None
    shape: str | None = None
    coating: str | None = None
    length_mm: Decimal | None = None
    shoulder_type: str | None = None
    coverage_type: str | None = None
    compatible_watch_model: str | None = None
    mounting_type: str | None = None
    end_type: str | None = None
    extra_specs: dict[str, Any] = Field(default_factory=dict)


class RuleResultRead(BaseModel):
    rule: str
    label: str
    status: str
    expected: str | float | int | None = None
    actual: str | float | int | None = None
    explanation: str


class CompatibilityRead(ORMModel):
    id: int | None = None
    watch_id: int
    part_id: int
    compatibility_status: CompatibilityStatus
    compatibility_score: int
    verification_method: VerificationMethod
    fit_type: FitType
    notes: str | None = None
    evidence_source: str | None = None
    rule_results: list[RuleResultRead] = Field(default_factory=list)
    verified_at: datetime | None = None
    evidence: list["CompatibilityEvidenceRead"] = Field(default_factory=list)


class CompatibilityEvidenceRead(ORMModel):
    id: int
    evidence_type: EvidenceType
    source_name: str
    source_url: str
    note: str | None = None
    verified_at: datetime | None = None


class PartVariantRead(ORMModel):
    id: int
    sku: str | None = None
    name: str | None = None
    material: str | None = None
    color: str | None = None
    end_type: str | None = None
    active: bool = True


class PartSummary(ORMModel):
    id: int
    name: str
    part_number: str | None = None
    category: PartCategory
    subcategory: str | None = None
    fit_scope: str = "MODEL_SPECIFIC"
    image_url: str | None = None
    verification_status: VerificationStatus
    brand: BrandRead | None = None
    specification: PartSpecificationRead | None = None
    compatibility: CompatibilityRead | None = None
    lowest_price: Decimal | None = None
    currency: str | None = None
    offer_count: int = 0
    manufacturer: str | None = None
    manufacturer_part_number: str | None = None
    official_product_url: str | None = None
    primary_image: MediaRead | None = None
    created_at: datetime | None = None
    variants: list[PartVariantRead] = Field(default_factory=list)

    @model_validator(mode="after")
    def hide_unreviewed_legacy_image(self):
        if self.primary_image is None:
            self.image_url = None
        return self


class PartDetail(PartSummary):
    description: str | None = None
    compatible_watches: list[WatchSummary] = Field(default_factory=list)


class PartFilterOptions(BaseModel):
    materials: list[str] = Field(default_factory=list)
    colors: list[str] = Field(default_factory=list)
    styles: list[str] = Field(default_factory=list)
    bracelet_types: list[str] = Field(default_factory=list)
    subcategories: list[str] = Field(default_factory=list)


class FacetValue(BaseModel):
    value: str
    count: int


class PartFacets(BaseModel):
    materials: list[FacetValue] = Field(default_factory=list)
    colors: list[FacetValue] = Field(default_factory=list)
    lug_widths: list[FacetValue] = Field(default_factory=list)
    end_types: list[FacetValue] = Field(default_factory=list)
    brands: list[FacetValue] = Field(default_factory=list)
    styles: list[FacetValue] = Field(default_factory=list)
    bracelet_types: list[FacetValue] = Field(default_factory=list)
    shapes: list[FacetValue] = Field(default_factory=list)
    coatings: list[FacetValue] = Field(default_factory=list)
    outer_diameters: list[FacetValue] = Field(default_factory=list)
    inner_diameters: list[FacetValue] = Field(default_factory=list)
    thicknesses: list[FacetValue] = Field(default_factory=list)
    subcategories: list[FacetValue] = Field(default_factory=list)
    spring_bar_diameters: list[FacetValue] = Field(default_factory=list)
    shoulder_types: list[FacetValue] = Field(default_factory=list)
    coverage_types: list[FacetValue] = Field(default_factory=list)
    watch_models: list[FacetValue] = Field(default_factory=list)
    marketplaces: list[FacetValue] = Field(default_factory=list)
    availability: list[FacetValue] = Field(default_factory=list)
    currencies: list[FacetValue] = Field(default_factory=list)
    priced_part_count: int = 0


class MarketplaceRead(ORMModel):
    id: int
    name: str
    slug: str
    logo_url: str | None = None
    base_url: str
    active: bool


class OfferRead(ORMModel):
    id: int
    part_id: int
    variant_id: int | None = None
    title: str
    seller_name: str | None = None
    price: Decimal | None = None
    currency: str
    image_url: str | None = None
    stock_status: StockStatus
    source_type: OfferSourceType
    is_sample: bool
    last_checked_at: datetime | None = None
    marketplace: MarketplaceRead
    redirect_url: str | None = None
    lifecycle_status: OfferLifecycleStatus
    availability_source: AvailabilitySource = AvailabilitySource.UNKNOWN
    availability_checked_at: datetime | None = None
    price_checked_at: datetime | None = None
    url_checked_at: datetime | None = None
    market_region: str | None = None
    ships_to_korea: bool | None = None
    domestic_shipping: bool = False
    shipping_origin: str | None = None
    shipping_info: str | None = None
    primary_image: MediaRead | None = None

    @computed_field
    @property
    def freshness(self) -> str:
        from app.core.config import get_settings
        from app.marketplace.dto import aware
        if self.lifecycle_status.value in {"OUT_OF_STOCK", "ENDED", "BROKEN"}:
            return "UNAVAILABLE"
        checked = self.last_checked_at
        if checked is None or datetime.now(UTC) - aware(checked) > timedelta(hours=get_settings().offer_stale_hours):
            return "STALE"
        return "ACTIVE"


class WatchCreate(BaseModel):
    brand_id: int
    model_name: str = Field(min_length=1, max_length=160)
    reference_number: str = Field(min_length=1, max_length=100)
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    description: str | None = None
    release_year: int | None = Field(default=None, ge=1800, le=2200)
    image_url: str | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED


class PartCreate(BaseModel):
    brand_id: int | None = None
    name: str = Field(min_length=1, max_length=180)
    part_number: str | None = None
    category: PartCategory
    subcategory: PartSubcategory | None = None
    fit_scope: PartFitScope = PartFitScope.MODEL_SPECIFIC
    description: str | None = None
    image_url: str | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED


class OfferCreate(BaseModel):
    part_id: int
    variant_id: int | None = None
    marketplace_id: int
    external_product_id: str | None = None
    seller_name: str | None = None
    title: str
    price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="KRW", min_length=3, max_length=3)
    image_url: str | None = None
    product_url: HttpUrl
    affiliate_url: HttpUrl | None = None
    stock_status: StockStatus = StockStatus.UNKNOWN
    source_type: OfferSourceType = OfferSourceType.ADMIN
    is_sample: bool = False
    lifecycle_status: OfferLifecycleStatus = OfferLifecycleStatus.UNKNOWN
    availability_source: AvailabilitySource = AvailabilitySource.UNKNOWN
    availability_checked_at: datetime | None = None
    price_checked_at: datetime | None = None
    url_checked_at: datetime | None = None
    market_region: str | None = Field(default=None, min_length=2, max_length=2)
    ships_to_korea: bool | None = None
    domestic_shipping: bool = False
    shipping_origin: str | None = Field(default=None, max_length=80)
    shipping_info: str | None = None

    @field_validator("product_url", "affiliate_url")
    @classmethod
    def require_https(cls, value: HttpUrl | None):
        if value is not None and value.scheme != "https":
            raise ValueError("Marketplace URLs must use HTTPS")
        return value
