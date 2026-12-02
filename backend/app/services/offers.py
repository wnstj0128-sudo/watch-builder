from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Marketplace, MarketplaceOffer, OfferPriceHistory


def normalize_offer_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("Marketplace offer URL must use HTTPS")
    host = parsed.hostname.lower()
    port = f":{parsed.port}" if parsed.port and parsed.port != 443 else ""
    path = parsed.path.rstrip("/") or "/"
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    return urlunsplit(("https", host + port, path, query, ""))


def validate_offer(
    db: Session,
    marketplace_id: int,
    product_url: str,
    *,
    exclude_offer_id: int | None = None,
) -> str:
    marketplace = db.get(Marketplace, marketplace_id)
    if not marketplace or not marketplace.active:
        raise ValueError("Marketplace is not active")
    normalized = normalize_offer_url(product_url)
    offer_host = urlsplit(normalized).hostname or ""
    marketplace_host = urlsplit(marketplace.base_url).hostname or ""
    if not marketplace_host or not (
        offer_host == marketplace_host or offer_host.endswith("." + marketplace_host)
    ):
        raise ValueError("Offer URL does not belong to the selected marketplace")
    duplicate = db.scalar(select(MarketplaceOffer).where(
        MarketplaceOffer.normalized_product_url == normalized,
        *([MarketplaceOffer.id != exclude_offer_id] if exclude_offer_id else []),
    ))
    if duplicate:
        raise ValueError("Offer URL is already registered")
    return normalized


def record_offer_price(db: Session, offer: MarketplaceOffer) -> None:
    """Append a history row only when the normalized price observation changes."""
    if offer.price is None:
        return
    latest = db.scalar(
        select(OfferPriceHistory)
        .where(OfferPriceHistory.offer_id == offer.id)
        .order_by(OfferPriceHistory.observed_at.desc(), OfferPriceHistory.id.desc())
        .limit(1)
    )
    if latest and latest.price == offer.price and latest.currency == offer.currency:
        return
    db.add(
        OfferPriceHistory(
            offer_id=offer.id,
            price=offer.price,
            currency=offer.currency,
        )
    )
