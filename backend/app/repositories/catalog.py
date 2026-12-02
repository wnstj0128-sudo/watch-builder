from difflib import SequenceMatcher

from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.importers.normalization import normalize_brand_name, normalize_identifier, normalize_watch_query
from app.models.entities import (
    Brand,
    BrandAlias,
    Compatibility,
    Marketplace,
    MarketplaceOffer,
    Part,
    PartSpecification,
    PartVariant,
    Watch,
    WatchAlias,
    WatchSpecification,
)
from app.models.enums import (
    COMPATIBLE_STATUSES,
    OfferLifecycleStatus,
    PartCategory,
    VerificationStatus,
    WatchPublicationStatus,
)


class CatalogRepository:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _watch_visibility(*statements):
        settings = get_settings()
        result = list(statements)
        if not settings.include_sample_data:
            result = [item.where(Watch.verification_status != VerificationStatus.SAMPLE) for item in result]
        if settings.is_production or settings.require_publishable_catalog:
            result = [item.where(Watch.publication_status == WatchPublicationStatus.PUBLISHABLE) for item in result]
        return tuple(result)

    def watches(self, q: str | None, page: int, page_size: int) -> tuple[list[Watch], int]:
        stmt = select(Watch).options(
            joinedload(Watch.brand).selectinload(Brand.media),
            joinedload(Watch.specification),
            selectinload(Watch.media),
        )
        count_stmt = select(func.count(Watch.id))
        stmt, count_stmt = self._watch_visibility(stmt, count_stmt)
        if q:
            brands = tuple(self.db.scalars(select(Brand.name)).all())
            normalized = normalize_watch_query(q, brands)
            term = f"%{q.strip()}%"
            alias_match = Watch.aliases.any(WatchAlias.normalized_alias.startswith(normalized)) if normalized else False
            condition = or_(Watch.model_name.ilike(term), Watch.reference_number.ilike(term), Watch.slug.ilike(term), alias_match)
            stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        total = self.db.scalar(count_stmt) or 0
        items = self.db.scalars(stmt.order_by(Watch.model_name).offset((page - 1) * page_size).limit(page_size)).unique().all()
        return list(items), total

    def ranked_watch_search(
        self,
        query: str,
        limit: int = 20,
        *,
        allow_fuzzy: bool = False,
    ) -> list[Watch]:
        """Index-backed exact/prefix candidate retrieval followed by deterministic ranking."""
        brands = tuple(self.db.scalars(select(Brand.name)).all())
        raw = normalize_identifier(query)
        brand_raw = normalize_brand_name(query)
        without_brand = normalize_watch_query(query, brands)
        needle = without_brand or raw
        if not needle and not brand_raw:
            return []
        conditions = [
            Brand.normalized_name.startswith(brand_raw),
            Brand.aliases.any(BrandAlias.normalized_alias.startswith(brand_raw)),
        ]
        if needle:
            conditions.extend((
                Watch.normalized_reference == needle,
                Watch.normalized_model_name == needle,
                Watch.aliases.any(WatchAlias.normalized_alias == needle),
                Watch.normalized_reference.startswith(needle),
                Watch.normalized_model_name.startswith(needle),
                Watch.aliases.any(WatchAlias.normalized_alias.startswith(needle)),
            ))
        stmt = (
            select(Watch)
            .join(Watch.brand)
            .where(or_(*conditions))
            .options(
                joinedload(Watch.brand).selectinload(Brand.media),
                joinedload(Watch.specification),
                selectinload(Watch.aliases),
                selectinload(Watch.media),
            )
            .limit(max(limit * 4, 40))
        )
        stmt, = self._watch_visibility(stmt)
        candidates = list(self.db.scalars(stmt).unique().all())

        fuzzy_scores: dict[int, float] = {}
        if not candidates and allow_fuzzy and len(needle) >= 5:
            # Fuzzy matching is suggestion-only and runs over a small indexed
            # two-character prefix block. It never confirms a canonical watch.
            block = needle[:2]
            fuzzy_stmt = (
                select(Watch)
                .where(or_(
                    Watch.normalized_reference.startswith(block),
                    Watch.normalized_model_name.startswith(block),
                    Watch.aliases.any(WatchAlias.normalized_alias.startswith(block)),
                ))
                .options(
                    joinedload(Watch.brand).selectinload(Brand.media),
                    joinedload(Watch.specification),
                    selectinload(Watch.aliases),
                    selectinload(Watch.media),
                )
                .limit(max(limit * 4, 40))
            )
            fuzzy_stmt, = self._watch_visibility(fuzzy_stmt)
            blocked = list(self.db.scalars(fuzzy_stmt).unique().all())
            for watch in blocked:
                values = {
                    watch.normalized_reference or "",
                    watch.normalized_model_name or "",
                    *(alias.normalized_alias for alias in watch.aliases),
                }
                ratio = max(
                    SequenceMatcher(None, needle, value).ratio()
                    for value in values
                    if value
                )
                if ratio >= 0.86:
                    fuzzy_scores[watch.id] = ratio
                    candidates.append(watch)

        def score(watch: Watch) -> tuple[int, str, str]:
            aliases = {item.normalized_alias for item in watch.aliases}
            value = 0
            if needle:
                if watch.normalized_reference == needle:
                    value = 1000
                elif needle in aliases:
                    value = 950
                elif watch.normalized_model_name == needle:
                    value = 900
                elif (watch.normalized_reference or "").startswith(needle):
                    value = 800
                elif any(alias.startswith(needle) for alias in aliases):
                    value = 750
                elif (watch.normalized_model_name or "").startswith(needle):
                    value = 700
            if value == 0 and (watch.brand.normalized_name or "").startswith(brand_raw):
                value = 600
            elif value == 0 and watch.id in fuzzy_scores:
                value = 500 + int(fuzzy_scores[watch.id] * 100)
            if watch.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.OFFICIAL_VERIFIED,
                VerificationStatus.TRUSTED_VERIFIED,
                VerificationStatus.REVIEWED,
            }:
                value += 20
            value += {"CORE_COMPLETE": 3, "PARTIAL": 2, "MINIMAL": 1}.get(watch.data_completeness.value, 0)
            return (-value, watch.brand.name, watch.model_name)

        return sorted(candidates, key=score)[:limit]

    def watch(self, watch_id: int) -> Watch | None:
        stmt = select(Watch).where(Watch.id == watch_id)
        stmt, = self._watch_visibility(stmt)
        return self.db.scalar(
            stmt
            .options(
                joinedload(Watch.brand).selectinload(Brand.media),
                joinedload(Watch.specification).joinedload(WatchSpecification.movement),
            )
            .options(selectinload(Watch.media))
        )

    @staticmethod
    def part_category_condition(category: str | None):
        if not category:
            return None
        if category == "OTHER":
            return Part.category.notin_((
                PartCategory.STRAP,
                PartCategory.BRACELET,
                PartCategory.BEZEL,
                PartCategory.CRYSTAL,
            ))
        return Part.category == PartCategory(category)

    def parts_for_watch(
        self,
        watch_id: int,
        category: str | None,
        page: int,
        page_size: int,
        *,
        materials: list[str] | None = None,
        colors: list[str] | None = None,
        styles: list[str] | None = None,
        bracelet_types: list[str] | None = None,
        subcategories: list[str] | None = None,
        lug_widths: list[Decimal] | None = None,
        end_types: list[str] | None = None,
        brands: list[str] | None = None,
        shapes: list[str] | None = None,
        coatings: list[str] | None = None,
        outer_diameters: list[Decimal] | None = None,
        inner_diameters: list[Decimal] | None = None,
        thicknesses: list[Decimal] | None = None,
        spring_bar_diameters: list[Decimal] | None = None,
        shoulder_types: list[str] | None = None,
        coverage_types: list[str] | None = None,
        watch_models: list[str] | None = None,
        marketplaces: list[str] | None = None,
        availability: list[OfferLifecycleStatus] | None = None,
        currencies: list[str] | None = None,
        has_price: bool | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        sort: str = "RECOMMENDED",
    ) -> tuple[list[tuple[Part, Compatibility]], int]:
        condition = Compatibility.compatibility_status.in_(COMPATIBLE_STATUSES)
        stmt = (
            select(Part, Compatibility)
            .join(Compatibility, Compatibility.part_id == Part.id)
            .where(Compatibility.watch_id == watch_id, condition)
            .options(
                joinedload(Part.brand),
                joinedload(Part.specification),
                selectinload(Part.offers).joinedload(MarketplaceOffer.marketplace),
                selectinload(Part.offers).selectinload(MarketplaceOffer.media),
            )
            .options(
                selectinload(Part.media),
                selectinload(Part.variants),
                selectinload(Compatibility.evidence),
            )
        )
        count_stmt = select(func.count(Compatibility.id)).join(Part).where(Compatibility.watch_id == watch_id, condition)
        category_condition = self.part_category_condition(category)
        if category_condition is not None:
            stmt, count_stmt = stmt.where(category_condition), count_stmt.where(category_condition)
        specification_filters = (
            (styles, PartSpecification.style),
            (bracelet_types, PartSpecification.bracelet_type),
            (lug_widths, PartSpecification.width_mm),
            (shapes, PartSpecification.shape),
            (coatings, PartSpecification.coating),
            (outer_diameters, PartSpecification.outer_diameter_mm),
            (inner_diameters, PartSpecification.inner_diameter_mm),
            (thicknesses, PartSpecification.thickness_mm),
            (spring_bar_diameters, PartSpecification.spring_bar_diameter_mm),
            (shoulder_types, PartSpecification.shoulder_type),
            (coverage_types, PartSpecification.coverage_type),
            (watch_models, PartSpecification.compatible_watch_model),
        )
        for values, column in specification_filters:
            if values:
                condition = Part.specification.has(column.in_(values))
                stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        variant_filters = (
            (materials, PartSpecification.material, PartVariant.material),
            (colors, PartSpecification.color, PartVariant.color),
            (end_types, PartSpecification.end_type, PartVariant.end_type),
        )
        for values, specification_column, variant_column in variant_filters:
            if values:
                condition = or_(
                    Part.specification.has(specification_column.in_(values)),
                    Part.variants.any(
                        and_(PartVariant.active.is_(True), variant_column.in_(values))
                    ),
                )
                stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        if subcategories:
            conditions = [Part.subcategory.in_(subcategories)]
            if "SPRING_BAR" in subcategories:
                conditions.append(Part.category == PartCategory.SPRING_BAR)
            condition = or_(*conditions)
            stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        if brands:
            condition = or_(
                Part.brand.has(Brand.name.in_(brands)),
                Part.manufacturer.in_(brands),
            )
            stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)

        visible_offer = MarketplaceOffer.lifecycle_status.notin_((
            OfferLifecycleStatus.ENDED,
            OfferLifecycleStatus.BROKEN,
        ))
        offer_conditions = [visible_offer]
        if not get_settings().include_sample_data:
            offer_conditions.append(MarketplaceOffer.is_sample.is_(False))
        if marketplaces:
            offer_conditions.append(
                MarketplaceOffer.marketplace.has(Marketplace.name.in_(marketplaces))
            )
        if availability:
            offer_conditions.append(MarketplaceOffer.lifecycle_status.in_(availability))
        if currencies:
            offer_conditions.append(MarketplaceOffer.currency.in_(currencies))
        if has_price is True or min_price is not None or max_price is not None:
            offer_conditions.append(MarketplaceOffer.price.is_not(None))
        if min_price is not None:
            offer_conditions.append(MarketplaceOffer.price >= min_price)
        if max_price is not None:
            offer_conditions.append(MarketplaceOffer.price <= max_price)
        if (
            marketplaces
            or availability
            or currencies
            or has_price is True
            or min_price is not None
            or max_price is not None
        ):
            condition = Part.offers.any(and_(*offer_conditions))
            stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        elif has_price is False:
            priced_offer_conditions = [
                visible_offer,
                MarketplaceOffer.price.is_not(None),
            ]
            if not get_settings().include_sample_data:
                priced_offer_conditions.append(MarketplaceOffer.is_sample.is_(False))
            condition = ~Part.offers.any(and_(*priced_offer_conditions))
            stmt, count_stmt = stmt.where(condition), count_stmt.where(condition)
        if not get_settings().include_sample_data:
            stmt = stmt.where(Part.verification_status != VerificationStatus.SAMPLE)
            count_stmt = count_stmt.where(Part.verification_status != VerificationStatus.SAMPLE)
        total = self.db.scalar(count_stmt) or 0
        price_conditions = [
            MarketplaceOffer.part_id == Part.id,
            visible_offer,
            MarketplaceOffer.price.is_not(None),
        ]
        if not get_settings().include_sample_data:
            price_conditions.append(MarketplaceOffer.is_sample.is_(False))
        if currencies:
            price_conditions.append(MarketplaceOffer.currency.in_(currencies))
        lowest_price = (
            select(func.min(MarketplaceOffer.price))
            .where(*price_conditions)
            .correlate(Part)
            .scalar_subquery()
        )
        order_by = {
            "PRICE_LOW": (lowest_price.is_(None), lowest_price.asc(), Part.name.asc()),
            "PRICE_HIGH": (lowest_price.is_(None), lowest_price.desc(), Part.name.asc()),
            "NEWEST": (Part.created_at.desc(), Part.name.asc()),
        }.get(
            sort,
            (Compatibility.compatibility_score.desc(), Part.name.asc()),
        )
        rows = self.db.execute(
            stmt.order_by(*order_by).offset((page - 1) * page_size).limit(page_size)
        ).unique().all()
        return list(rows), total

    def faceted_parts(self, watch_id: int, category: str) -> list[Part]:
        condition = self.part_category_condition(category)
        stmt = (
            select(Part)
            .join(Compatibility, Compatibility.part_id == Part.id)
            .where(
                Compatibility.watch_id == watch_id,
                Compatibility.compatibility_status.in_(COMPATIBLE_STATUSES),
            )
            .options(
                joinedload(Part.brand),
                joinedload(Part.specification),
                selectinload(Part.offers).joinedload(MarketplaceOffer.marketplace),
                selectinload(Part.offers).selectinload(MarketplaceOffer.media),
                selectinload(Part.variants),
            )
        )
        if condition is not None:
            stmt = stmt.where(condition)
        if not get_settings().include_sample_data:
            stmt = stmt.where(Part.verification_status != VerificationStatus.SAMPLE)
        return list(self.db.scalars(stmt.order_by(Part.name)).unique().all())

    def part(self, part_id: int) -> Part | None:
        stmt = select(Part).where(Part.id == part_id)
        if not get_settings().include_sample_data:
            stmt = stmt.where(Part.verification_status != VerificationStatus.SAMPLE)
        return self.db.scalar(
            stmt
            .options(
                joinedload(Part.brand),
                joinedload(Part.specification),
                selectinload(Part.offers).joinedload(MarketplaceOffer.marketplace),
                selectinload(Part.offers).selectinload(MarketplaceOffer.media),
                selectinload(Part.media),
                selectinload(Part.variants),
                selectinload(Part.compatibilities).joinedload(Compatibility.watch).joinedload(Watch.brand),
                selectinload(Part.compatibilities).selectinload(Compatibility.evidence),
            )
        )

    def compatibility(self, part_id: int, watch_id: int) -> Compatibility | None:
        return self.db.scalar(
            select(Compatibility).where(Compatibility.part_id == part_id, Compatibility.watch_id == watch_id)
            .options(selectinload(Compatibility.evidence))
        )
