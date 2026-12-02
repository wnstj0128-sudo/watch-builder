from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.marketplace.dto import purchase_url_allowed
from app.models.entities import MarketplaceListing, MarketplaceListingClick
from app.repositories.catalog import CatalogRepository
from app.schemas.common import ApiResponse
from app.services.marketplace_search import MarketplaceSearchService


router = APIRouter()
PART_TYPES = {"STRAP", "BRACELET", "BEZEL", "BEZEL_INSERT", "CRYSTAL", "SPRING_BAR", "CASEBACK", "CROWN", "OTHER"}
MARKETPLACES = {"ALIEXPRESS", "EBAY", "AMAZON", "COUPANG"}


def category(value):
    value = value.upper()
    if value not in PART_TYPES:
        raise HTTPException(422, "Unsupported part_type")
    return value


@router.get("/watches/{watch_id}/marketplace", response_model=ApiResponse[dict])
async def search_marketplace(
    watch_id: int, part_type: str = Query(max_length=32),
    marketplace: list[str] | None = Query(default=None),
    sort: Literal["RECOMMENDED", "PRICE_ASC", "PRICE_DESC", "COMPATIBILITY"] = "RECOMMENDED",
    limit: int = Query(default=20, ge=1, le=100),
    material: list[str] | None = Query(default=None), color: list[str] | None = Query(default=None),
    compatibility_status: list[Literal["CONFIRMED", "PROBABLE", "UNKNOWN"]] | None = Query(default=None),
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    min_price: float | None = Query(default=None, ge=0), max_price: float | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    part_type = category(part_type)
    selected = list(dict.fromkeys(x.upper() for x in marketplace)) if marketplace else None
    if selected and not set(selected) <= MARKETPLACES:
        raise HTTPException(422, "Unsupported marketplace")
    if (min_price is not None or max_price is not None) and not currency:
        raise HTTPException(422, "currency is required for price bounds")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "Invalid price range")
    watch = CatalogRepository(db).watch(watch_id)
    if not watch:
        raise HTTPException(404, "Watch not found")
    return ApiResponse(data=await MarketplaceSearchService(db).search(watch, part_type,
        marketplaces=selected, sort=sort, limit=limit, material=material, color=color,
        compatibility_status=compatibility_status, currency=currency.upper() if currency else None,
        min_price=min_price, max_price=max_price))


class ListingClickRequest(BaseModel):
    watch_id: int
    part_type: str


@router.post("/marketplace/listings/{listing_id}/click", response_model=ApiResponse[dict])
def listing_click(listing_id: int, body: ListingClickRequest, db: Session = Depends(get_db)):
    part_type = category(body.part_type)
    watch = CatalogRepository(db).watch(body.watch_id)
    listing = db.get(MarketplaceListing, listing_id)
    if not watch or not listing:
        raise HTTPException(404, "Watch or listing not found")
    result = MarketplaceSearchService(db)._result(watch, part_type, listing)
    if result is None:
        raise HTTPException(410, "Listing is unavailable or incompatible")
    target = listing.affiliate_url or listing.product_url
    if not purchase_url_allowed(target, listing.marketplace):
        raise HTTPException(410, "Invalid purchase URL")
    db.add(MarketplaceListingClick(watch_id=watch.id, listing_id=listing.id,
        marketplace=listing.marketplace, part_type=part_type,
        purchase_url_type="AFFILIATE" if listing.affiliate_url else "DIRECT"))
    db.commit()
    return ApiResponse(data={"purchase_url": target, "purchase_url_type": result["purchase_url_type"]})
