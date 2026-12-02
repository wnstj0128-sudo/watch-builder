"""Provider-independent observations. Missing upstream facts remain null."""
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel, Field, computed_field


class ProviderStatus(StrEnum):
    OK = "OK"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    TEMPORARY_ERROR = "TEMPORARY_ERROR"
    AUTH_ERROR = "AUTH_ERROR"
    RATE_LIMITED = "RATE_LIMITED"
    PARTIAL = "PARTIAL"
    REFRESHING = "REFRESHING"


def utcnow() -> datetime:
    return datetime.now(UTC)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def safe_url(value: str | None) -> str | None:
    if not value or any(ord(c) < 32 for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return None
        if parsed.port not in {None, 80, 443}:
            return None
        return value
    except ValueError:
        return None


def purchase_url_allowed(value: str | None, marketplace: str) -> bool:
    if not safe_url(value):
        return False
    host = urlsplit(value).hostname.lower()
    domains = {
        "ALIEXPRESS": ("aliexpress.com", "aliexpress.us", "aliexpress.ru"),
        "EBAY": ("ebay.com", "ebay.co.uk", "ebay.de", "ebay.fr", "ebay.it", "ebay.es", "ebay.ca", "ebay.com.au", "ebay.at", "ebay.ie", "ebay.ch", "ebay.nl", "ebay.be", "ebay.pl", "ebay.com.sg", "ebay.com.hk"),
        "AMAZON": ("amazon.com", "amazon.co.uk", "amazon.de", "amazon.co.jp", "amzn.to"),
        "COUPANG": ("coupang.com",),
    }.get(marketplace, ())
    return any(host == d or host.endswith("." + d) for d in domains)


def canonical_url(value: str) -> str:
    p = urlsplit(value)
    tracking = {"spm", "aff_fcid", "aff_fsk", "aff_platform", "aff_trace_key", "sk", "scm", "algo_pvid", "algo_exp_id", "campid", "customid", "mkcid", "mkevt", "mkrid", "hash"}
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_") and k.lower() not in tracking]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(sorted(query)), ""))


class ListingObservation(BaseModel):
    marketplace: str
    external_product_id: str | None = Field(default=None, max_length=200)
    title: str = Field(min_length=1, max_length=1000)
    image_url: str | None = None
    price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    currency: str | None = None
    original_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    seller: str | None = None
    product_url: str | None = None
    affiliate_url: str | None = None
    availability: str = "UNKNOWN"
    shipping_info: dict | None = None
    rating: float | None = None
    review_count: int | None = None
    last_checked_at: datetime = Field(default_factory=utcnow)

    @computed_field
    @property
    def purchase_url(self) -> str | None:
        return self.affiliate_url or self.product_url

    @property
    def identity_key(self) -> str:
        if self.external_product_id:
            value = "id:" + self.external_product_id
        elif self.product_url:
            value = "url:" + canonical_url(self.product_url)
        else:
            value = f"fallback:{self.title.casefold().strip()}|{(self.seller or '').casefold()}|{self.price}|{self.currency}"
        return sha256(value.encode()).hexdigest()


class SearchOutcome(BaseModel):
    status: ProviderStatus
    items: list[ListingObservation] = Field(default_factory=list)
    # Only locally defined error codes, never upstream response bodies/URLs.
    error: str | None = None


def deduplicate(items: list[ListingObservation]) -> list[ListingObservation]:
    result: dict[tuple[str, str], ListingObservation] = {}
    for item in items:
        key = (item.marketplace, item.identity_key)
        previous = result.get(key)
        if previous is None or aware(item.last_checked_at) >= aware(previous.last_checked_at):
            result[key] = item
    return list(result.values())
