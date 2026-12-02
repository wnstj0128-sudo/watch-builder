"""Import display-only product media exposed by official Shopify storefronts.

The Shopify catalog image policy allows images to be rendered in real time in
connection with the related merchant listing, but prohibits server downloads,
caching, and reuse. This importer therefore stores only the remote URL, binds
it to its MarketplaceOffer, and sets ``cache_allowed=False``.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.session import SessionLocal
from app.models.entities import MarketplaceOffer, MarketplaceOfferMedia
from app.models.enums import MediaStatus, RightsStatus, SourceType


ALLOWED_STORES = {
    "www.strapcode.com",
    "unclestraps.com",
    "www.crafterblue.com",
    "www.namokimods.com",
}
USER_AGENT = "WatchBuilderCatalog/1.0 (+local reviewed catalog import)"


def _product_json_url(product_url: str) -> str | None:
    parsed = urlsplit(product_url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    if parsed.hostname not in ALLOWED_STORES or "products" not in segments:
        return None
    index = segments.index("products")
    if index + 1 >= len(segments):
        return None
    handle = segments[index + 1]
    return f"{parsed.scheme}://{parsed.netloc}/products/{handle}.json"


def _fetch_product(url: str) -> dict:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=25) as response:
        payload = json.load(response)
    return payload.get("product", payload)


def import_media(*, limit: int | None = None) -> dict[str, int]:
    db = SessionLocal()
    counters = {"examined": 0, "created": 0, "updated": 0, "skipped": 0, "failed": 0}
    try:
        offers = list(db.scalars(
            select(MarketplaceOffer)
            .where(MarketplaceOffer.is_sample.is_(False))
            .options(selectinload(MarketplaceOffer.media))
            .order_by(MarketplaceOffer.id)
        ).all())
        if limit is not None:
            offers = offers[:limit]
        now = datetime.now(UTC)
        for offer in offers:
            product_json_url = _product_json_url(offer.product_url)
            if product_json_url is None:
                counters["skipped"] += 1
                continue
            counters["examined"] += 1
            try:
                product = _fetch_product(product_json_url)
                image = product.get("image") or {}
                image_url = str(image.get("src") or "").strip()
                if not image_url:
                    counters["skipped"] += 1
                    continue
                external_id = str(product.get("id") or "").strip()
                if external_id:
                    offer.external_product_id = external_id
                media = db.scalar(select(MarketplaceOfferMedia).where(
                    MarketplaceOfferMedia.offer_id == offer.id,
                    MarketplaceOfferMedia.image_url == image_url,
                ))
                if media is None:
                    media = MarketplaceOfferMedia(
                        offer=offer,
                        image_url=image_url,
                        thumbnail_url=image_url,
                        source_url=offer.product_url,
                        source_type=SourceType.SELLER,
                        rights_status=RightsStatus.APPROVED_REMOTE,
                        image_status=MediaStatus.ACTIVE,
                        display_allowed=True,
                        cache_allowed=False,
                        is_primary=True,
                        last_checked_at=now,
                    )
                    db.add(media)
                    counters["created"] += 1
                else:
                    media.thumbnail_url = image_url
                    media.source_url = offer.product_url
                    media.source_type = SourceType.SELLER
                    media.rights_status = RightsStatus.APPROVED_REMOTE
                    media.image_status = MediaStatus.ACTIVE
                    media.display_allowed = True
                    media.cache_allowed = False
                    media.is_primary = True
                    media.last_checked_at = now
                    counters["updated"] += 1
                db.commit()
            except Exception:
                db.rollback()
                counters["failed"] += 1
        return counters
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--confirm-provider-policy",
        action="store_true",
        help="Required acknowledgement that Shopify catalog images are remote-render-only and non-cacheable.",
    )
    args = parser.parse_args()
    if not args.confirm_provider_policy:
        raise SystemExit("Refusing import without --confirm-provider-policy")
    print(json.dumps(import_media(limit=args.limit), indent=2))


if __name__ == "__main__":
    main()
