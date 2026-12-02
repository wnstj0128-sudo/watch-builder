from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin_key
from app.db.session import get_db
from app.core.config import get_settings
from app.marketplace.providers import (
    AdminVerifiedProvider,
    AmazonCreatorsProvider,
    EbayBrowseProvider,
    KoreanMarketplaceProvider,
    ManualProvider,
    MerchantFeedProvider,
    OfficialStoreProvider,
    SellerFeedProvider,
)
from app.models.entities import (
    Brand,
    BrandMedia,
    Compatibility,
    CompatibilityCandidate,
    CompatibilityEvidence,
    ExternalProduct,
    ImportBatch,
    ImportItem,
    MarketplaceOffer,
    MarketplaceOfferMedia,
    MarketplaceListing,
    MissingPartDemand,
    MissingWatchDemand,
    Part,
    PartMedia,
    Watch,
    WatchDataSource,
    WatchMedia,
    WatchSpecification,
)
from app.models.enums import (
    CompatibilityStatus,
    CompatibilityCandidateStatus,
    ImportItemStatus,
    MappingStatus,
    OfferLifecycleStatus,
    RightsStatus,
    MediaStatus,
    WatchPublicationStatus,
    VerificationMethod,
    VerificationStatus,
)
from app.schemas.catalog import OfferCreate, PartCreate, WatchCreate
from app.schemas.common import ApiResponse
from app.schemas.operations import ImportBatchCreate, ReviewAction
from app.services.import_staging import ImportStagingService
from app.services.data_budget import DataBudgetService
from app.services.offers import record_offer_price, validate_offer
from app.services.master_brands import MasterBrandService
from app.services.publication import APPROVED_RIGHTS, CatalogPublicationService


router = APIRouter(dependencies=[Depends(require_admin_key)])


@router.get("/watches", response_model=ApiResponse[list[dict]])
def list_admin_watches(db: Session = Depends(get_db)):
    items = db.scalars(select(Watch).order_by(Watch.id)).all()
    return ApiResponse(data=[{"id": item.id, "model_name": item.model_name, "reference_number": item.reference_number, "verification_status": item.verification_status.value} for item in items])


@router.get("/parts", response_model=ApiResponse[list[dict]])
def list_admin_parts(db: Session = Depends(get_db)):
    items = db.scalars(select(Part).order_by(Part.id)).all()
    return ApiResponse(data=[{"id": item.id, "name": item.name, "category": item.category.value, "verification_status": item.verification_status.value} for item in items])


@router.get("/offers", response_model=ApiResponse[list[dict]])
def list_admin_offers(db: Session = Depends(get_db)):
    items = db.scalars(select(MarketplaceOffer).order_by(MarketplaceOffer.id)).all()
    return ApiResponse(data=[{
        "id": item.id,
        "part_id": item.part_id,
        "title": item.title,
        "price": str(item.price) if item.price is not None else None,
        "currency": item.currency,
        "product_url": item.product_url,
        "lifecycle_status": item.lifecycle_status.value,
        "availability_source": item.availability_source.value,
        "market_region": item.market_region,
        "ships_to_korea": item.ships_to_korea,
        "domestic_shipping": item.domestic_shipping,
        "availability_checked_at": item.availability_checked_at.isoformat() if item.availability_checked_at else None,
        "price_checked_at": item.price_checked_at.isoformat() if item.price_checked_at else None,
        "url_checked_at": item.url_checked_at.isoformat() if item.url_checked_at else None,
        "is_sample": item.is_sample,
    } for item in items])


@router.get("/review/summary", response_model=ApiResponse[dict])
def review_summary(db: Session = Depends(get_db)):
    def count(model, *conditions):
        return len(db.scalars(select(model).where(*conditions)).all())
    return ApiResponse(data={
        "import_items": count(ImportItem, ImportItem.status.in_((ImportItemStatus.MATCHED, ImportItemStatus.REVIEW_REQUIRED))),
        "watch_media": count(WatchMedia, WatchMedia.rights_status == RightsStatus.REVIEW_REQUIRED),
        "brand_media": count(BrandMedia, BrandMedia.rights_status == RightsStatus.REVIEW_REQUIRED),
        "part_media": count(PartMedia, PartMedia.rights_status == RightsStatus.REVIEW_REQUIRED),
        "compatibility": count(Compatibility, Compatibility.compatibility_status == CompatibilityStatus.UNVERIFIED),
        "compatibility_candidates": count(
            CompatibilityCandidate,
            CompatibilityCandidate.status.notin_((
                CompatibilityCandidateStatus.VERIFIED,
                CompatibilityCandidateStatus.SPEC_MATCH,
                CompatibilityCandidateStatus.LIKELY,
                CompatibilityCandidateStatus.REJECTED,
            )),
        ),
        "external_products": count(ExternalProduct, ExternalProduct.mapping_status != MappingStatus.MAPPED),
    })


@router.get("/dashboard", response_model=ApiResponse[dict])
def data_quality_dashboard(db: Session = Depends(get_db)):
    def count(model, *conditions) -> int:
        stmt = select(func.count()).select_from(model)
        if conditions:
            stmt = stmt.where(*conditions)
        return db.scalar(stmt) or 0

    actual_watches = count(Watch, Watch.verification_status != VerificationStatus.SAMPLE)
    actual_parts = count(Part, Part.verification_status != VerificationStatus.SAMPLE)
    total_brands = count(Brand)
    approved_brand_logos = db.scalar(
        select(func.count(func.distinct(BrandMedia.brand_id))).where(
            BrandMedia.rights_status.in_(APPROVED_RIGHTS),
            BrandMedia.image_status == MediaStatus.ACTIVE,
        )
    ) or 0
    review_brand_logos = count(
        BrandMedia, BrandMedia.rights_status == RightsStatus.REVIEW_REQUIRED
    )
    watches_with_image = db.scalar(
        select(func.count(func.distinct(WatchMedia.watch_id)))
        .join(Watch, Watch.id == WatchMedia.watch_id)
        .where(
            WatchMedia.rights_status.in_(APPROVED_RIGHTS),
            WatchMedia.image_status == MediaStatus.ACTIVE,
            Watch.verification_status != VerificationStatus.SAMPLE,
        )
    ) or 0
    part_media_ids = set(db.scalars(
        select(func.distinct(PartMedia.part_id))
        .join(Part, Part.id == PartMedia.part_id)
        .where(
            PartMedia.rights_status.in_(APPROVED_RIGHTS),
            PartMedia.image_status == MediaStatus.ACTIVE,
            Part.verification_status != VerificationStatus.SAMPLE,
        )
    ).all())
    offer_media_ids = set(db.scalars(
        select(func.distinct(MarketplaceOffer.part_id))
        .join(MarketplaceOfferMedia, MarketplaceOfferMedia.offer_id == MarketplaceOffer.id)
        .join(Part, Part.id == MarketplaceOffer.part_id)
        .where(
            MarketplaceOfferMedia.rights_status.in_(APPROVED_RIGHTS),
            MarketplaceOfferMedia.image_status == MediaStatus.ACTIVE,
            MarketplaceOffer.is_sample.is_(False),
            Part.verification_status != VerificationStatus.SAMPLE,
        )
    ).all())
    parts_with_image = len(part_media_ids | offer_media_ids)
    parts_with_offer = db.scalar(
        select(func.count(func.distinct(MarketplaceOffer.part_id)))
        .join(Part, Part.id == MarketplaceOffer.part_id)
        .where(
            MarketplaceOffer.is_sample.is_(False),
            Part.verification_status != VerificationStatus.SAMPLE,
            MarketplaceOffer.lifecycle_status.notin_((
                OfferLifecycleStatus.ENDED,
                OfferLifecycleStatus.BROKEN,
            )),
        )
    ) or 0
    parts_with_evidence = db.scalar(
        select(func.count(func.distinct(Compatibility.part_id)))
        .join(CompatibilityEvidence, CompatibilityEvidence.compatibility_id == Compatibility.id)
        .join(Part, Part.id == Compatibility.part_id)
        .where(Part.verification_status != VerificationStatus.SAMPLE)
    ) or 0
    complete_specs = db.scalar(
        select(func.count(WatchSpecification.id))
        .join(Watch, Watch.id == WatchSpecification.watch_id)
        .where(
            WatchSpecification.case_diameter_mm.is_not(None),
            WatchSpecification.lug_width_mm.is_not(None),
            Watch.verification_status != VerificationStatus.SAMPLE,
        )
    ) or 0
    active_statuses = (
        OfferLifecycleStatus.ACTIVE,
        OfferLifecycleStatus.ACTIVE_VERIFIED,
        OfferLifecycleStatus.ACTIVE_URL_ONLY,
    )
    candidate_pending = count(
        CompatibilityCandidate,
        CompatibilityCandidate.status.notin_((
            CompatibilityCandidateStatus.VERIFIED,
            CompatibilityCandidateStatus.SPEC_MATCH,
            CompatibilityCandidateStatus.LIKELY,
            CompatibilityCandidateStatus.REJECTED,
        )),
    )
    korean_offer_conditions = (
        MarketplaceOffer.is_sample.is_(False),
        MarketplaceOffer.market_region == "KR",
        MarketplaceOffer.domestic_shipping.is_(True),
        MarketplaceOffer.lifecycle_status.notin_((OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)),
    )
    parts_with_korean_offer = db.scalar(
        select(func.count(func.distinct(MarketplaceOffer.part_id))).where(*korean_offer_conditions)
    ) or 0
    parts_with_foreign_offer = db.scalar(
        select(func.count(func.distinct(MarketplaceOffer.part_id))).where(
            MarketplaceOffer.is_sample.is_(False),
            MarketplaceOffer.market_region.is_not(None),
            MarketplaceOffer.market_region != "KR",
            MarketplaceOffer.lifecycle_status.notin_((OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)),
        )
    ) or 0
    parts_with_compatibility = db.scalar(
        select(func.count(func.distinct(Compatibility.part_id)))
        .join(Part, Part.id == Compatibility.part_id)
        .where(
            Compatibility.compatibility_status.in_((
                CompatibilityStatus.VERIFIED,
                CompatibilityStatus.SPEC_MATCH,
                CompatibilityStatus.LIKELY,
            )),
            Part.verification_status != VerificationStatus.SAMPLE,
        )
    ) or 0

    def ratio(value: int, total: int) -> float:
        return round(value / total, 4) if total else 0.0

    return ApiResponse(data={
        "counts": {
            "real_watches": actual_watches,
            "sample_watches": count(Watch, Watch.verification_status == VerificationStatus.SAMPLE),
            "approved_watch_images": watches_with_image,
            "watch_without_image": max(actual_watches - watches_with_image, 0),
            "fully_publishable_watches": count(
                Watch, Watch.publication_status == WatchPublicationStatus.PUBLISHABLE
            ),
            "watch_review_required": count(
                Watch,
                Watch.verification_status != VerificationStatus.SAMPLE,
                Watch.publication_status != WatchPublicationStatus.PUBLISHABLE,
            ),
            "master_brands": count(Brand, Brand.master_scope.is_(True)),
            "total_brands": total_brands,
            "approved_brand_logos": approved_brand_logos,
            "brand_text_fallback": max(total_brands - approved_brand_logos, 0),
            "brand_logo_review_required": review_brand_logos,
            "catalog_started_brands": count(
                Brand,
                Brand.master_scope.is_(True),
                Brand.watches.any(),
            ),
            "real_parts": actual_parts,
            "sample_parts": count(Part, Part.verification_status == VerificationStatus.SAMPLE),
            "approved_part_images": parts_with_image,
            "part_without_image": max(actual_parts - parts_with_image, 0),
            "parts_with_korean_offer": parts_with_korean_offer,
            "parts_with_foreign_offer": parts_with_foreign_offer,
            "parts_with_compatibility": parts_with_compatibility,
            "parts_without_compatibility": max(actual_parts - parts_with_compatibility, 0),
            "compatibility_pending": candidate_pending + count(
                Compatibility,
                Compatibility.compatibility_status == CompatibilityStatus.UNVERIFIED,
            ),
            "active_offers": count(
                MarketplaceOffer,
                MarketplaceOffer.lifecycle_status.in_(active_statuses),
                MarketplaceOffer.is_sample.is_(False),
            ),
            "korean_offers": count(MarketplaceOffer, *korean_offer_conditions),
            "international_offers": count(
                MarketplaceOffer,
                MarketplaceOffer.is_sample.is_(False),
                MarketplaceOffer.market_region.is_not(None),
                MarketplaceOffer.market_region != "KR",
            ),
            "out_of_stock_offers": count(
                MarketplaceOffer,
                MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.OUT_OF_STOCK,
            ),
            "broken_offers": count(
                MarketplaceOffer,
                MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.BROKEN,
            ),
            "missing_watches": count(MissingWatchDemand),
            "missing_parts": count(MissingPartDemand),
        },
        "quality": {
            "watch_with_approved_image": ratio(watches_with_image, actual_watches),
            "brand_with_approved_logo": ratio(approved_brand_logos, total_brands),
            "watch_with_core_specs": ratio(complete_specs, actual_watches),
            "part_with_image": ratio(parts_with_image, actual_parts),
            "part_with_offer": ratio(parts_with_offer, actual_parts),
            "part_with_compatibility_evidence": ratio(parts_with_evidence, actual_parts),
            "korean_offer_coverage": ratio(parts_with_korean_offer, actual_parts),
            "any_offer_coverage": ratio(parts_with_offer, actual_parts),
        },
        "data_budget": DataBudgetService().snapshot().as_dict(),
    })


@router.get("/compatibility-candidates", response_model=ApiResponse[list[dict]])
def list_compatibility_candidates(db: Session = Depends(get_db)):
    items = db.scalars(
        select(CompatibilityCandidate).order_by(CompatibilityCandidate.id.desc()).limit(500)
    ).all()
    return ApiResponse(data=[{
        "id": item.id,
        "watch_id": item.watch_id,
        "part_id": item.part_id,
        "external_product_id": item.external_product_id,
        "status": item.status.value,
        "reason": item.reason,
        "evidence_snapshot": item.evidence_snapshot,
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
    } for item in items])


@router.patch(
    "/compatibility-candidates/{item_id}/status/{candidate_status}",
    response_model=ApiResponse[dict],
)
def review_compatibility_candidate(
    item_id: int,
    candidate_status: CompatibilityCandidateStatus,
    payload: ReviewAction,
    db: Session = Depends(get_db),
):
    item = db.get(CompatibilityCandidate, item_id)
    if not item:
        raise HTTPException(404, "Compatibility candidate not found")
    item.status = candidate_status
    item.reason = payload.note or item.reason
    if candidate_status in {
        CompatibilityCandidateStatus.VERIFIED,
        CompatibilityCandidateStatus.SPEC_MATCH,
        CompatibilityCandidateStatus.LIKELY,
        CompatibilityCandidateStatus.REJECTED,
    }:
        from datetime import UTC, datetime

        item.reviewed_at = datetime.now(UTC)
    db.commit()
    return ApiResponse(data={"id": item.id, "status": item.status.value})


@router.post("/imports", response_model=ApiResponse[dict], status_code=201)
def stage_import(payload: ImportBatchCreate, db: Session = Depends(get_db)):
    batch = ImportStagingService(db).stage(
        payload.target_type, payload.source, payload.source_type, payload.rows
    )
    return ApiResponse(data={"id": batch.id, "status": batch.status.value, "row_count": batch.row_count})


@router.get("/imports", response_model=ApiResponse[list[dict]])
def list_imports(db: Session = Depends(get_db)):
    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.id.desc())).all()
    return ApiResponse(data=[{
        "id": item.id,
        "target_type": item.target_type.value,
        "source": item.source,
        "source_type": item.source_type.value,
        "status": item.status.value,
        "row_count": item.row_count,
        "success_count": item.success_count,
        "rejected_count": item.rejected_count,
    } for item in batches])


@router.get("/imports/{batch_id}/items", response_model=ApiResponse[list[dict]])
def list_import_items(batch_id: int, db: Session = Depends(get_db)):
    items = db.scalars(
        select(ImportItem).where(ImportItem.batch_id == batch_id).order_by(ImportItem.id)
    ).all()
    return ApiResponse(data=[{
        "id": item.id,
        "status": item.status.value,
        "raw_data": item.raw_data,
        "candidate_watch_id": item.candidate_watch_id,
        "candidate_part_id": item.candidate_part_id,
        "rejection_reason": item.rejection_reason,
    } for item in items])


@router.post("/imports/items/{item_id}/approve", response_model=ApiResponse[dict])
def approve_import_item(item_id: int, payload: ReviewAction, db: Session = Depends(get_db)):
    try:
        item = ImportStagingService(db).approve(item_id, payload.note)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return ApiResponse(data={"id": item.id, "status": item.status.value})


@router.post("/imports/items/{item_id}/reject", response_model=ApiResponse[dict])
def reject_import_item(item_id: int, payload: ReviewAction, db: Session = Depends(get_db)):
    try:
        item = ImportStagingService(db).reject(item_id, payload.note)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return ApiResponse(data={"id": item.id, "status": item.status.value})


@router.get("/demand/missing-watches", response_model=ApiResponse[list[dict]])
def missing_watch_demand(db: Session = Depends(get_db)):
    items = db.scalars(
        select(MissingWatchDemand).order_by(MissingWatchDemand.search_count.desc()).limit(200)
    ).all()
    return ApiResponse(data=[{
        "query": item.display_query,
        "normalized_query": item.normalized_query,
        "count": item.search_count,
        "last_seen_at": item.last_seen_at.isoformat(),
    } for item in items])


@router.get("/demand/missing-parts", response_model=ApiResponse[list[dict]])
def missing_part_demand(db: Session = Depends(get_db)):
    items = db.scalars(
        select(MissingPartDemand).order_by(MissingPartDemand.view_count.desc()).limit(200)
    ).all()
    return ApiResponse(data=[{
        "watch_id": item.watch_id,
        "category": item.category,
        "filters": item.filter_signature,
        "count": item.view_count,
        "last_seen_at": item.last_seen_at.isoformat(),
    } for item in items])


@router.get("/review/catalog", response_model=ApiResponse[dict])
def catalog_review_queue(db: Session = Depends(get_db)):
    watch_media = db.scalars(select(WatchMedia).where(WatchMedia.rights_status.notin_(APPROVED_RIGHTS))).all()
    part_media = db.scalars(select(PartMedia).where(PartMedia.rights_status.notin_(APPROVED_RIGHTS))).all()
    offer_media = db.scalars(select(MarketplaceOfferMedia).where(
        MarketplaceOfferMedia.rights_status.notin_(APPROVED_RIGHTS)
    )).all()
    sources = db.scalars(select(WatchDataSource).order_by(WatchDataSource.watch_id, WatchDataSource.field_name)).all()
    external = db.scalars(select(ExternalProduct).where(ExternalProduct.mapping_status != MappingStatus.MAPPED)).all()
    evidence = db.scalars(select(CompatibilityEvidence).order_by(CompatibilityEvidence.compatibility_id)).all()
    return ApiResponse(data={
        "watch_media": [{"id": x.id, "watch_id": x.watch_id, "source_url": x.source_url, "rights_status": x.rights_status.value} for x in watch_media],
        "part_media": [{"id": x.id, "part_id": x.part_id, "source_url": x.source_url, "rights_status": x.rights_status.value} for x in part_media],
        "offer_media": [{"id": x.id, "offer_id": x.offer_id, "source_url": x.source_url, "rights_status": x.rights_status.value} for x in offer_media],
        "watch_sources": [{"id": x.id, "watch_id": x.watch_id, "field_name": x.field_name, "verification_status": x.verification_status.value} for x in sources],
        "external_products": [{"id": x.id, "raw_title": x.raw_title, "mapping_status": x.mapping_status.value} for x in external],
        "compatibility_evidence": [{"id": x.id, "compatibility_id": x.compatibility_id, "evidence_type": x.evidence_type.value, "source_url": x.source_url} for x in evidence],
    })


@router.get("/marketplace-providers", response_model=ApiResponse[list[dict]])
def marketplace_provider_status(db: Session = Depends(get_db)):
    settings = get_settings()
    providers = {
        "manual": ManualProvider(),
        "admin_verified": AdminVerifiedProvider(),
        "merchant_feed": MerchantFeedProvider(),
        "seller_feed": SellerFeedProvider(),
        "official_store": OfficialStoreProvider(),
        "korean_marketplace": KoreanMarketplaceProvider(),
        "amazon_creators": AmazonCreatorsProvider(settings),
        "ebay_browse": EbayBrowseProvider(settings),
    }
    from app.services.marketplace_search import MarketplaceSearchService
    return ApiResponse(data=[
        {
            "provider": name,
            "status": provider.status,
            "capabilities": asdict(provider.capabilities),
        }
        for name, provider in providers.items()
    ] + MarketplaceSearchService(db).health())


@router.post("/master-brands/sync", response_model=ApiResponse[dict])
def sync_master_brands(db: Session = Depends(get_db)):
    return ApiResponse(data=asdict(MasterBrandService(db).sync()))


class MarketplacePartLink(BaseModel):
    part_id: int | None


@router.patch("/marketplace-listings/{listing_id}/part", response_model=ApiResponse[dict])
def link_marketplace_part(listing_id: int, body: MarketplacePartLink, db: Session = Depends(get_db)):
    listing = db.get(MarketplaceListing, listing_id)
    if listing is None or body.part_id is not None and db.get(Part, body.part_id) is None:
        raise HTTPException(404, "Listing or part not found")
    # Authenticated review connects identity only; it never creates fitment evidence.
    listing.part_id = body.part_id
    db.commit()
    return ApiResponse(data={"listing_id": listing.id, "part_id": listing.part_id})


@router.post("/publication/refresh", response_model=ApiResponse[dict])
def refresh_publication_status(db: Session = Depends(get_db)):
    return ApiResponse(data=CatalogPublicationService(db).refresh_all_watches())


@router.get("/brand-coverage", response_model=ApiResponse[list[dict]])
def brand_coverage(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Brand.id,
            Brand.canonical_name,
            Brand.korean_name,
            Brand.english_name,
            Brand.data_status,
            func.count(Watch.id).label("watch_count"),
            func.count(func.distinct(WatchMedia.watch_id)).filter(
                WatchMedia.rights_status.in_(APPROVED_RIGHTS),
                WatchMedia.image_status == MediaStatus.ACTIVE,
            ).label("image_count"),
            func.count(func.distinct(Watch.id)).filter(
                Watch.publication_status == WatchPublicationStatus.PUBLISHABLE
            ).label("publishable_count"),
        )
        .outerjoin(Watch, Watch.brand_id == Brand.id)
        .outerjoin(WatchMedia, WatchMedia.watch_id == Watch.id)
        .where(Brand.master_scope.is_(True))
        .group_by(Brand.id)
        .order_by(Brand.catalog_tier, Brand.canonical_name)
    ).all()
    return ApiResponse(data=[{
        "id": row.id,
        "canonical_name": row.canonical_name,
        "korean_name": row.korean_name,
        "english_name": row.english_name,
        "data_status": row.data_status.value,
        "watch_count": row.watch_count,
        "approved_image_count": row.image_count,
        "publishable_count": row.publishable_count,
    } for row in rows])


@router.patch("/watches/{item_id}/verification/{verification_status}", response_model=ApiResponse[dict])
def review_watch(item_id: int, verification_status: VerificationStatus, db: Session = Depends(get_db)):
    item = db.get(Watch, item_id)
    if not item:
        raise HTTPException(404, "Watch not found")
    item.verification_status = verification_status
    CatalogPublicationService(db).refresh_watch(item)
    db.commit()
    return ApiResponse(data={
        "id": item.id,
        "verification_status": item.verification_status.value,
        "publication_status": item.publication_status.value,
    })


@router.patch("/parts/{item_id}/verification/{verification_status}", response_model=ApiResponse[dict])
def review_part(item_id: int, verification_status: VerificationStatus, db: Session = Depends(get_db)):
    item = db.get(Part, item_id)
    if not item:
        raise HTTPException(404, "Part not found")
    item.verification_status = verification_status
    db.commit()
    return ApiResponse(data={"id": item.id, "verification_status": item.verification_status.value})


@router.patch("/watch-media/{item_id}/rights/{rights_status}", response_model=ApiResponse[dict])
def review_watch_media(item_id: int, rights_status: RightsStatus, db: Session = Depends(get_db)):
    item = db.get(WatchMedia, item_id)
    if not item:
        raise HTTPException(404, "Watch media not found")
    item.rights_status = rights_status
    item.image_status = (
        MediaStatus.ACTIVE if rights_status in APPROVED_RIGHTS else MediaStatus.REVIEW_REQUIRED
    )
    CatalogPublicationService(db).refresh_watch(item.watch)
    db.commit()
    return ApiResponse(data={"id": item.id, "rights_status": item.rights_status.value})


@router.patch("/part-media/{item_id}/rights/{rights_status}", response_model=ApiResponse[dict])
def review_part_media(item_id: int, rights_status: RightsStatus, db: Session = Depends(get_db)):
    item = db.get(PartMedia, item_id)
    if not item:
        raise HTTPException(404, "Part media not found")
    item.rights_status = rights_status
    item.image_status = (
        MediaStatus.ACTIVE if rights_status in APPROVED_RIGHTS else MediaStatus.REVIEW_REQUIRED
    )
    db.commit()
    return ApiResponse(data={"id": item.id, "rights_status": item.rights_status.value})


@router.patch(
    "/compatibilities/{item_id}/status/{compatibility_status}",
    response_model=ApiResponse[dict],
)
def review_compatibility(
    item_id: int,
    compatibility_status: CompatibilityStatus,
    db: Session = Depends(get_db),
):
    item = db.get(Compatibility, item_id)
    if not item:
        raise HTTPException(404, "Compatibility not found")
    if compatibility_status == CompatibilityStatus.VERIFIED:
        evidence = db.scalars(
            select(CompatibilityEvidence).where(CompatibilityEvidence.compatibility_id == item.id)
        ).all()
        if not evidence:
            raise HTTPException(409, "VERIFIED compatibility requires evidence")
        item.verification_method = VerificationMethod.MANUAL_REVIEW
    item.compatibility_status = compatibility_status
    db.commit()
    return ApiResponse(data={"id": item.id, "status": item.compatibility_status.value})


@router.post("/watches", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def create_watch(payload: WatchCreate, db: Session = Depends(get_db)):
    item = Watch(**payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return ApiResponse(data={"id": item.id})


@router.put("/watches/{item_id}", response_model=ApiResponse[dict])
def update_watch(item_id: int, payload: WatchCreate, db: Session = Depends(get_db)):
    item = db.get(Watch, item_id)
    if not item: raise HTTPException(404, "Watch not found")
    for key, value in payload.model_dump().items(): setattr(item, key, value)
    db.commit(); return ApiResponse(data={"id": item.id})


@router.delete("/watches/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watch(item_id: int, db: Session = Depends(get_db)):
    item = db.get(Watch, item_id)
    if not item: raise HTTPException(404, "Watch not found")
    db.delete(item); db.commit(); return Response(status_code=204)


@router.post("/parts", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def create_part(payload: PartCreate, db: Session = Depends(get_db)):
    item = Part(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item)
    return ApiResponse(data={"id": item.id})


@router.put("/parts/{item_id}", response_model=ApiResponse[dict])
def update_part(item_id: int, payload: PartCreate, db: Session = Depends(get_db)):
    item = db.get(Part, item_id)
    if not item: raise HTTPException(404, "Part not found")
    for key, value in payload.model_dump().items(): setattr(item, key, value)
    db.commit(); return ApiResponse(data={"id": item.id})


@router.delete("/parts/{item_id}", status_code=204)
def delete_part(item_id: int, db: Session = Depends(get_db)):
    item = db.get(Part, item_id)
    if not item: raise HTTPException(404, "Part not found")
    db.delete(item); db.commit(); return Response(status_code=204)


@router.post("/offers", response_model=ApiResponse[dict], status_code=201)
def create_offer(payload: OfferCreate, db: Session = Depends(get_db)):
    values = payload.model_dump(mode="json")
    try:
        values["normalized_product_url"] = validate_offer(
            db, payload.marketplace_id, str(payload.product_url)
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    item = MarketplaceOffer(**values)
    db.add(item)
    db.flush()
    record_offer_price(db, item)
    db.commit()
    db.refresh(item)
    return ApiResponse(data={"id": item.id})


@router.put("/offers/{item_id}", response_model=ApiResponse[dict])
def update_offer(item_id: int, payload: OfferCreate, db: Session = Depends(get_db)):
    item = db.get(MarketplaceOffer, item_id)
    if not item: raise HTTPException(404, "Offer not found")
    values = payload.model_dump(mode="json")
    try:
        values["normalized_product_url"] = validate_offer(
            db, payload.marketplace_id, str(payload.product_url), exclude_offer_id=item_id
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    for key, value in values.items(): setattr(item, key, value)
    db.flush()
    record_offer_price(db, item)
    db.commit(); return ApiResponse(data={"id": item.id})


@router.delete("/offers/{item_id}", status_code=204)
def delete_offer(item_id: int, db: Session = Depends(get_db)):
    item = db.get(MarketplaceOffer, item_id)
    if not item: raise HTTPException(404, "Offer not found")
    db.delete(item); db.commit(); return Response(status_code=204)
