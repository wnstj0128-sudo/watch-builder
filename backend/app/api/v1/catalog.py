import logging
from decimal import Decimal
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.session import get_db
from app.models.entities import Brand, Marketplace, MarketplaceOffer, Part, Watch
from app.core.config import get_settings
from app.models.enums import AnalyticsEventType, OfferLifecycleStatus, PartCategory
from app.repositories.catalog import CatalogRepository
from app.schemas.catalog import (
    BrandRead,
    CompatibilityRead,
    MarketplaceRead,
    OfferRead,
    PartDetail,
    PartFilterOptions,
    PartFacets,
    PartSummary,
    WatchDetail,
    WatchSummary,
    WatchSuggestion,
)
from app.schemas.common import ApiResponse
from app.schemas.operations import WatchSelectionEvent
from app.services.analytics import DatabaseAnalyticsService
from app.services.catalog import CatalogService
from app.services.demand import DemandTrackingService


router = APIRouter()
logger = logging.getLogger("watch_builder.search")


def _log_watch_search(
    operation: str,
    query: str,
    result_count: int,
    started: float,
    request_status: str,
) -> None:
    logger.info(
        "%s query=%r normalized_length=%d result_count=%d latency_ms=%.2f status=%s",
        operation,
        query[:100],
        len("".join(character for character in query.upper() if character.isalnum())),
        result_count,
        (perf_counter() - started) * 1000,
        request_status,
    )


@router.get("/watches", response_model=ApiResponse[list[WatchSummary]])
def list_watches(
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = CatalogRepository(db).watches(q, page, page_size)
    return ApiResponse(data=items, meta=CatalogService.page_meta(page, page_size, total))


@router.get("/watches/search", response_model=ApiResponse[list[WatchSummary]])
def search_watches(
    q: str = Query(min_length=1, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    started = perf_counter()
    total = 0
    request_status = "error"
    try:
        items = CatalogRepository(db).ranked_watch_search(q, limit=page_size)
        total = len(items)
        DatabaseAnalyticsService(db).track(
            AnalyticsEventType.WATCH_SEARCH,
            properties={"query": q[:100], "result_count": total},
        )
        if total == 0:
            DemandTrackingService(db).missing_watch(q)
        request_status = "success"
        return ApiResponse(data=items, meta=CatalogService.page_meta(page, page_size, total))
    finally:
        _log_watch_search("watch_search", q, total, started, request_status)


@router.get("/watches/autocomplete", response_model=ApiResponse[list[WatchSuggestion]])
def autocomplete_watches(
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
):
    started = perf_counter()
    result_count = 0
    request_status = "error"
    try:
        items = CatalogRepository(db).ranked_watch_search(
            q,
            limit=limit,
            allow_fuzzy=True,
        )
        data = [WatchSuggestion(
            id=item.id,
            brand=item.brand.name,
            model_name=item.model_name,
            reference_number=item.reference_number,
            thumbnail_url=(item.primary_image.thumbnail_url or item.primary_image.image_url) if item.primary_image else None,
            brand_logo_url=item.brand.primary_logo.logo_url if item.brand.primary_logo else None,
            verification_status=item.verification_status,
        ) for item in items]
        result_count = len(data)
        request_status = "success"
        return ApiResponse(data=data)
    finally:
        _log_watch_search("watch_autocomplete", q, result_count, started, request_status)


@router.get("/watches/{watch_id}", response_model=ApiResponse[WatchDetail])
def get_watch(watch_id: int, db: Session = Depends(get_db)):
    data = CatalogService(db).watch_detail(watch_id)
    if not data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Watch not found")
    DatabaseAnalyticsService(db).track(AnalyticsEventType.WATCH_VIEW, watch_id=watch_id)
    return ApiResponse(data=data)


@router.get("/watches/{watch_id}/compatible-parts", response_model=ApiResponse[list[PartSummary]])
def compatible_parts(
    watch_id: int,
    category: str | None = Query(default=None, max_length=40),
    materials: list[str] | None = Query(default=None, alias="material"),
    colors: list[str] | None = Query(default=None, alias="color"),
    styles: list[str] | None = Query(default=None, alias="style"),
    bracelet_types: list[str] | None = Query(default=None, alias="bracelet_type"),
    subcategories: list[str] | None = Query(default=None, alias="subcategory"),
    lug_widths: list[Decimal] | None = Query(default=None, alias="lug_width"),
    end_types: list[str] | None = Query(default=None, alias="end_type"),
    brands: list[str] | None = Query(default=None, alias="brand"),
    shapes: list[str] | None = Query(default=None, alias="shape"),
    coatings: list[str] | None = Query(default=None, alias="coating"),
    outer_diameters: list[Decimal] | None = Query(default=None, alias="outer_diameter"),
    inner_diameters: list[Decimal] | None = Query(default=None, alias="inner_diameter"),
    thicknesses: list[Decimal] | None = Query(default=None, alias="thickness"),
    spring_bar_diameters: list[Decimal] | None = Query(default=None, alias="spring_bar_diameter"),
    shoulder_types: list[str] | None = Query(default=None, alias="shoulder_type"),
    coverage_types: list[str] | None = Query(default=None, alias="coverage_type"),
    watch_models: list[str] | None = Query(default=None, alias="watch_model"),
    marketplaces: list[str] | None = Query(default=None, alias="marketplace"),
    availability: list[OfferLifecycleStatus] | None = Query(default=None),
    currencies: list[str] | None = Query(default=None, alias="currency"),
    has_price: bool | None = Query(default=None),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    sort: str = Query(default="RECOMMENDED", pattern="^(RECOMMENDED|PRICE_LOW|PRICE_HIGH|NEWEST)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if not db.get(Watch, watch_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Watch not found")
    if category and category not in {item.value for item in PartCategory}:
        raise HTTPException(422, "Unsupported part category")
    items, meta = CatalogService(db).parts_for_watch(
        watch_id,
        category,
        page,
        page_size,
        materials=materials,
        colors=colors,
        styles=styles,
        bracelet_types=bracelet_types,
        subcategories=subcategories,
        lug_widths=lug_widths,
        end_types=end_types,
        brands=brands,
        shapes=shapes,
        coatings=coatings,
        outer_diameters=outer_diameters,
        inner_diameters=inner_diameters,
        thicknesses=thicknesses,
        spring_bar_diameters=spring_bar_diameters,
        shoulder_types=shoulder_types,
        coverage_types=coverage_types,
        watch_models=watch_models,
        marketplaces=marketplaces,
        availability=availability,
        currencies=currencies,
        has_price=has_price,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
    )
    DatabaseAnalyticsService(db).track(
        AnalyticsEventType.PART_CATEGORY_VIEW,
        watch_id=watch_id,
        properties={"category": category or "ALL"},
    )
    return ApiResponse(data=items, meta=meta)


@router.get(
    "/watches/{watch_id}/compatible-parts/facets",
    response_model=ApiResponse[PartFacets],
)
def compatible_part_facets(
    watch_id: int,
    category: str = Query(max_length=40),
    db: Session = Depends(get_db),
):
    if not db.get(Watch, watch_id):
        raise HTTPException(404, "Watch not found")
    if category not in {item.value for item in PartCategory}:
        raise HTTPException(422, "Unsupported part category")
    return ApiResponse(data=CatalogService(db).part_facets(watch_id, category))


@router.get(
    "/watches/{watch_id}/compatible-parts/filter-options",
    response_model=ApiResponse[PartFilterOptions],
)
def compatible_part_filter_options(
    watch_id: int,
    category: str = Query(max_length=40),
    db: Session = Depends(get_db),
):
    if not db.get(Watch, watch_id):
        raise HTTPException(404, "Watch not found")
    if category not in {item.value for item in PartCategory}:
        raise HTTPException(422, "Unsupported part category")
    return ApiResponse(data=CatalogService(db).part_filter_options(watch_id, category))


@router.post("/analytics/watch-selection", response_model=ApiResponse[dict[str, str]])
def track_watch_selection(payload: WatchSelectionEvent, db: Session = Depends(get_db)):
    if not db.get(Watch, payload.watch_id):
        raise HTTPException(404, "Watch not found")
    event_type = (
        AnalyticsEventType.AUTOCOMPLETE_SELECTION
        if payload.source == "AUTOCOMPLETE"
        else AnalyticsEventType.SEARCH_SELECTION
    )
    DatabaseAnalyticsService(db).track(event_type, watch_id=payload.watch_id)
    return ApiResponse(data={"status": "recorded"})


@router.get("/parts/{part_id}", response_model=ApiResponse[PartDetail])
def get_part(part_id: int, db: Session = Depends(get_db)):
    data = CatalogService(db).part_detail(part_id)
    if not data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Part not found")
    DatabaseAnalyticsService(db).track(AnalyticsEventType.PART_VIEW, part_id=part_id)
    return ApiResponse(data=data)


@router.get("/parts/{part_id}/compatibility/{watch_id}", response_model=ApiResponse[CompatibilityRead])
def get_compatibility(part_id: int, watch_id: int, db: Session = Depends(get_db)):
    item = CatalogRepository(db).compatibility(part_id, watch_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compatibility record not found")
    return ApiResponse(data=item)


@router.get("/parts/{part_id}/offers", response_model=ApiResponse[list[OfferRead]])
def get_offers(part_id: int, db: Session = Depends(get_db)):
    offers = db.scalars(
        select(MarketplaceOffer)
        .where(
            MarketplaceOffer.part_id == part_id,
            MarketplaceOffer.lifecycle_status.notin_((OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)),
            *([MarketplaceOffer.is_sample.is_(False)] if not get_settings().include_sample_data else []),
        )
        .options(
            joinedload(MarketplaceOffer.marketplace),
            selectinload(MarketplaceOffer.media),
        )
        .order_by(
            case(
                (
                    and_(
                        MarketplaceOffer.market_region == "KR",
                        MarketplaceOffer.domestic_shipping.is_(True),
                        MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.ACTIVE_VERIFIED,
                    ),
                    0,
                ),
                (
                    and_(
                        MarketplaceOffer.market_region == "KR",
                        MarketplaceOffer.domestic_shipping.is_(True),
                    ),
                    1,
                ),
                (MarketplaceOffer.ships_to_korea.is_(True), 2),
                (MarketplaceOffer.ships_to_korea.is_(None), 3),
                else_=4,
            ),
            case(
                (
                    MarketplaceOffer.lifecycle_status.in_((
                        OfferLifecycleStatus.ACTIVE,
                        OfferLifecycleStatus.ACTIVE_VERIFIED,
                        OfferLifecycleStatus.ACTIVE_URL_ONLY,
                    )),
                    0,
                ),
                (MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.OUT_OF_STOCK, 1),
                else_=2,
            ),
            MarketplaceOffer.price.is_(None),
            MarketplaceOffer.currency,
            MarketplaceOffer.price.asc(),
        )
    ).all()
    if not db.get(Part, part_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Part not found")
    DatabaseAnalyticsService(db).track(AnalyticsEventType.OFFER_VIEW, part_id=part_id)
    return ApiResponse(data=[CatalogService.offer_read(offer) for offer in offers])


@router.get("/brands", response_model=ApiResponse[list[BrandRead]])
def brands(db: Session = Depends(get_db)):
    return ApiResponse(
        data=db.scalars(
            select(Brand).options(selectinload(Brand.media)).order_by(Brand.name)
        ).all()
    )


@router.get("/marketplaces", response_model=ApiResponse[list[MarketplaceRead]])
def marketplaces(db: Session = Depends(get_db)):
    return ApiResponse(data=db.scalars(select(Marketplace).where(Marketplace.active.is_(True)).order_by(Marketplace.name)).all())
