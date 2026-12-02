from collections import Counter
from decimal import Decimal
import re
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Compatibility, MarketplaceOffer, Part, PartSpecification
from app.models.enums import (
    COMPATIBLE_STATUSES,
    MediaRole,
    MediaStatus,
    OfferLifecycleStatus,
    PartCategory,
    RightsStatus,
    VerificationStatus,
)
from app.repositories.catalog import CatalogRepository
from app.schemas.catalog import (
    CompatibilityRead,
    OfferRead,
    PartDetail,
    FacetValue,
    PartFacets,
    PartFilterOptions,
    PartSummary,
    MediaRead,
    WatchDetail,
)
from app.services.demand import DemandTrackingService


class CatalogService:
    _DISPLAYABLE_PRODUCT_RIGHTS = (
        RightsStatus.APPROVED,
        RightsStatus.APPROVED_REMOTE,
    )

    def __init__(self, db: Session):
        self.db = db
        self.repo = CatalogRepository(db)

    @staticmethod
    def _visible_media_rights() -> tuple[RightsStatus, ...]:
        settings = get_settings()
        if settings.local_allow_review_media and not settings.is_production:
            return (
                RightsStatus.APPROVED,
                RightsStatus.APPROVED_REMOTE,
                RightsStatus.REVIEW_REQUIRED,
                RightsStatus.UNKNOWN,
            )
        return (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)

    @staticmethod
    def _visible_media_statuses() -> tuple[MediaStatus, ...]:
        settings = get_settings()
        if settings.local_allow_review_media and not settings.is_production:
            return (MediaStatus.ACTIVE, MediaStatus.REVIEW_REQUIRED)
        return (MediaStatus.ACTIVE,)

    @classmethod
    def _is_visible_watch_media(cls, item) -> bool:
        if item.rights_status in (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE):
            return item.image_status == MediaStatus.ACTIVE
        settings = get_settings()
        if not settings.local_allow_review_media or settings.is_production:
            return False
        if item.rights_status not in (RightsStatus.REVIEW_REQUIRED, RightsStatus.UNKNOWN):
            return False
        if item.image_status not in (MediaStatus.ACTIVE, MediaStatus.REVIEW_REQUIRED):
            return False
        if not item.is_primary:
            return False
        match = re.search(r"Exactness score=(\d+)", item.rights_note or "")
        return bool(match and int(match.group(1)) >= 7)

    @staticmethod
    def page_meta(page: int, page_size: int, total: int) -> dict[str, int]:
        return {"page": page, "page_size": page_size, "total": total, "total_pages": ceil(total / page_size) if total else 0}

    def watch_detail(self, watch_id: int) -> WatchDetail | None:
        watch = self.repo.watch(watch_id)
        if not watch:
            return None
        counts = dict(
            self.db.execute(
                select(Part.category, func.count(Part.id))
                .join(Compatibility, Compatibility.part_id == Part.id)
                .where(
                    Compatibility.watch_id == watch_id,
                    Compatibility.compatibility_status.in_(COMPATIBLE_STATUSES),
                    *([Part.verification_status != VerificationStatus.SAMPLE] if not get_settings().include_sample_data else []),
                )
                .group_by(Part.category)
            ).all()
        )
        data = WatchDetail.model_validate(watch)
        mapped_counts = {key.value: value for key, value in counts.items()}
        mapped_counts["OTHER"] = sum(
            value
            for key, value in counts.items()
            if key not in {
                PartCategory.STRAP,
                PartCategory.BRACELET,
                PartCategory.BEZEL,
                PartCategory.CRYSTAL,
            }
        )
        data.compatible_part_counts = mapped_counts
        data.approved_media = [
            item for item in watch.media
            if self._is_visible_watch_media(item)
        ]
        return data

    @staticmethod
    def _offer_rank(offer: MarketplaceOffer) -> tuple[int, int, int]:
        active_verified = offer.lifecycle_status == OfferLifecycleStatus.ACTIVE_VERIFIED
        if offer.market_region == "KR" and offer.domestic_shipping and active_verified:
            region = 0
        elif offer.market_region == "KR" and offer.domestic_shipping:
            region = 1
        elif offer.ships_to_korea is True:
            region = 2
        elif offer.ships_to_korea is None:
            region = 3
        else:
            region = 4
        lifecycle = 0 if offer.lifecycle_status in (
            OfferLifecycleStatus.ACTIVE,
            OfferLifecycleStatus.ACTIVE_VERIFIED,
            OfferLifecycleStatus.ACTIVE_URL_ONLY,
        ) else 1
        return region, lifecycle, 1 if offer.price is None else 0

    @classmethod
    def _part_fallback_image(cls, part: Part) -> MediaRead | None:
        if part.primary_image is not None:
            return MediaRead.model_validate(part.primary_image)
        offers = sorted(part.offers, key=cls._offer_rank)
        for offer in offers:
            for media in sorted(offer.media, key=lambda item: (not item.is_primary, item.sort_order)):
                if (
                    media.rights_status in cls._DISPLAYABLE_PRODUCT_RIGHTS
                    and media.image_status == MediaStatus.ACTIVE
                    and media.display_allowed
                ):
                    return MediaRead(
                        id=media.id,
                        image_url=media.image_url,
                        thumbnail_url=media.thumbnail_url,
                        medium_url=media.medium_url,
                        source_type=media.source_type,
                        source_name=offer.marketplace.name,
                        source_url=media.source_url,
                        rights_status=media.rights_status,
                        media_role=MediaRole.PRIMARY,
                        display_allowed=media.display_allowed,
                        cache_allowed=media.cache_allowed,
                    )
        return None

    def parts_for_watch(
        self,
        watch_id: int,
        category: str | None,
        page: int,
        page_size: int,
        **filters: object,
    ):
        rows, total = self.repo.parts_for_watch(
            watch_id, category, page, page_size, **filters
        )
        items: list[PartSummary] = []
        for part, compatibility in rows:
            item = PartSummary.model_validate(part)
            item.compatibility = CompatibilityRead.model_validate(compatibility)
            available_offers = [
                offer for offer in part.offers
                if offer.lifecycle_status not in (OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)
                and (get_settings().include_sample_data or not offer.is_sample)
            ]
            available_offers.sort(key=self._offer_rank)
            selected_currencies = filters.get("currencies") or []
            priced = [
                offer for offer in available_offers
                if offer.price is not None
                and (not selected_currencies or offer.currency in selected_currencies)
            ]
            item.offer_count = len(available_offers)
            # Prices in different currencies are not comparable without an
            # exchange-rate source. Only expose a "lowest" price when all
            # considered offers use the same currency.
            if priced:
                preferred_rank = min(self._offer_rank(offer)[0] for offer in priced)
                preferred = [offer for offer in priced if self._offer_rank(offer)[0] == preferred_rank]
                cheapest = min(preferred, key=lambda offer: offer.price)
                item.lowest_price, item.currency = cheapest.price, cheapest.currency
            item.primary_image = self._part_fallback_image(part)
            items.append(item)
        if total == 0 and category:
            DemandTrackingService(self.db).missing_part(watch_id, category, filters)
        return items, self.page_meta(page, page_size, total)

    @staticmethod
    def _facet_values(counter: Counter[str]) -> list[FacetValue]:
        return [
            FacetValue(value=value, count=count)
            for value, count in sorted(counter.items(), key=lambda item: (-item[1], item[0].casefold()))
        ]

    @staticmethod
    def _number(value: Decimal | int | float | None) -> str | None:
        if value is None:
            return None
        decimal = Decimal(str(value))
        return format(decimal.normalize(), "f")

    def part_facets(self, watch_id: int, category: str) -> PartFacets:
        parts = self.repo.faceted_parts(watch_id, category)
        counters: dict[str, Counter[str]] = {
            name: Counter()
            for name in (
                "materials", "colors", "lug_widths", "end_types", "brands",
                "styles", "bracelet_types", "shapes", "coatings",
                "outer_diameters", "inner_diameters", "thicknesses",
                "subcategories", "spring_bar_diameters", "shoulder_types",
                "coverage_types", "watch_models", "marketplaces",
                "availability", "currencies",
            )
        }
        priced_part_count = 0
        for part in parts:
            spec = part.specification
            if spec is not None:
                attributes = {
                    "lug_widths": self._number(spec.width_mm),
                    "styles": spec.style,
                    "bracelet_types": spec.bracelet_type,
                    "shapes": spec.shape,
                    "coatings": spec.coating,
                    "outer_diameters": self._number(spec.outer_diameter_mm),
                    "inner_diameters": self._number(spec.inner_diameter_mm),
                    "thicknesses": self._number(spec.thickness_mm),
                    "spring_bar_diameters": self._number(spec.spring_bar_diameter_mm),
                    "shoulder_types": spec.shoulder_type,
                    "coverage_types": spec.coverage_type,
                    "watch_models": spec.compatible_watch_model,
                }
                for name, value in attributes.items():
                    if value:
                        counters[name][str(value)] += 1
            variant_values = {
                "materials": {
                    value
                    for value in (
                        spec.material if spec else None,
                        *(variant.material for variant in part.variants if variant.active),
                    )
                    if value
                },
                "colors": {
                    value
                    for value in (
                        spec.color if spec else None,
                        *(variant.color for variant in part.variants if variant.active),
                    )
                    if value
                },
                "end_types": {
                    value
                    for value in (
                        spec.end_type if spec else None,
                        *(variant.end_type for variant in part.variants if variant.active),
                    )
                    if value
                },
            }
            for name, values in variant_values.items():
                for value in values:
                    counters[name][value] += 1
            if part.subcategory is not None:
                counters["subcategories"][part.subcategory.value] += 1
            if part.category == PartCategory.SPRING_BAR:
                counters["subcategories"]["SPRING_BAR"] += 1
            brand = part.brand.name if part.brand else part.manufacturer
            if brand:
                counters["brands"][brand] += 1
            has_priced_offer = False
            for offer in part.offers:
                if offer.lifecycle_status in (OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN):
                    continue
                if not get_settings().include_sample_data and offer.is_sample:
                    continue
                counters["marketplaces"][offer.marketplace.name] += 1
                counters["availability"][offer.lifecycle_status.value] += 1
                if offer.price is not None:
                    counters["currencies"][offer.currency] += 1
                    has_priced_offer = True
            if has_priced_offer:
                priced_part_count += 1
        return PartFacets(
            **{
                name: self._facet_values(counter)
                for name, counter in counters.items()
            },
            priced_part_count=priced_part_count,
        )

    def part_filter_options(self, watch_id: int, category: str) -> PartFilterOptions:
        facets = self.part_facets(watch_id, category)
        return PartFilterOptions(
            materials=[item.value for item in facets.materials],
            colors=[item.value for item in facets.colors],
            styles=[item.value for item in facets.styles],
            bracelet_types=[item.value for item in facets.bracelet_types],
            subcategories=[item.value for item in facets.subcategories],
        )

    def part_detail(self, part_id: int) -> PartDetail | None:
        part = self.repo.part(part_id)
        if not part:
            return None
        data = PartDetail.model_validate(part)
        data.compatible_watches = [
            compatibility.watch
            for compatibility in part.compatibilities
            if compatibility.compatibility_status in COMPATIBLE_STATUSES
        ]
        data.offer_count = len([
            offer for offer in part.offers
            if offer.lifecycle_status not in (OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)
            and (get_settings().include_sample_data or not offer.is_sample)
        ])
        data.primary_image = self._part_fallback_image(part)
        return data

    @staticmethod
    def offer_read(offer: MarketplaceOffer) -> OfferRead:
        data = OfferRead.model_validate(offer)
        data.redirect_url = f"{get_settings().public_base_url.rstrip('/')}/r/{offer.id}"
        for media in sorted(offer.media, key=lambda item: (not item.is_primary, item.sort_order)):
            if (
                media.rights_status in CatalogService._DISPLAYABLE_PRODUCT_RIGHTS
                and media.image_status == MediaStatus.ACTIVE
                and media.display_allowed
            ):
                data.primary_image = MediaRead(
                    id=media.id,
                    image_url=media.image_url,
                    thumbnail_url=media.thumbnail_url,
                    medium_url=media.medium_url,
                    source_type=media.source_type,
                    source_name=offer.marketplace.name,
                    source_url=media.source_url,
                    rights_status=media.rights_status,
                    media_role=MediaRole.PRIMARY,
                    image_status=media.image_status,
                    display_allowed=media.display_allowed,
                    cache_allowed=media.cache_allowed,
                )
                break
        return data
