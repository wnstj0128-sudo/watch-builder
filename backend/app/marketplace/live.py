"""Official API transports. Never log authentication, signed bodies or raw errors.

AliExpress TOP: https://developer.alibaba.com/docs/api.htm?apiId=45803
eBay Browse: https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search
"""
import asyncio
import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import quote

import httpx

from app.core.config import Settings, get_settings
from app.marketplace.dto import ListingObservation, ProviderStatus, SearchOutcome, aware, purchase_url_allowed, safe_url, utcnow


def number(value):
    try:
        result = float(value)
        return result if 0 <= result < float("inf") else None
    except (ValueError, TypeError):
        return None


class ProviderFailure(Exception):
    def __init__(self, status: ProviderStatus, code: str):
        self.status, self.code = status, code
        super().__init__(code)


class LiveProvider:
    name = ""
    implementation = "IMPLEMENTED"
    required_fields: tuple[str, ...] = ()

    def __init__(self, settings: Settings, transport=None):
        self.settings = settings
        self.transport = transport
        self.last_success_at = None
        self.last_error = None

    @property
    def configured(self):
        return all(bool(getattr(self.settings, f).strip()) for f in self.required_fields)

    @property
    def configuration_status(self):
        return "CONFIGURED" if self.configured else "NOT_CONFIGURED"

    def health(self):
        return {"provider": self.name, "implementation": self.implementation,
                "status": self.configuration_status, "last_success_at": self.last_success_at,
                "last_error": self.last_error}

    async def search_products(self, query, *, watch=None, part_type=None, limit=20):
        if not self.configured:
            return SearchOutcome(status=ProviderStatus.NOT_CONFIGURED)
        if self.implementation != "IMPLEMENTED":
            return SearchOutcome(status=ProviderStatus.NOT_IMPLEMENTED)
        try:
            async with httpx.AsyncClient(timeout=self.settings.marketplace_timeout_seconds, transport=self.transport, follow_redirects=False) as client:
                items = await self._search(client, query, min(max(limit, 1), 50))
            valid = [item for item in items if purchase_url_allowed(item.purchase_url, self.name)]
            self.last_success_at, self.last_error = utcnow(), None
            return SearchOutcome(status=ProviderStatus.OK, items=valid)
        except ProviderFailure as exc:
            status, error = exc.status, exc.code
        except (httpx.TimeoutException, TimeoutError):
            status, error = ProviderStatus.TEMPORARY_ERROR, "TIMEOUT"
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            status = ProviderStatus.AUTH_ERROR if code in {401, 403} else ProviderStatus.RATE_LIMITED if code == 429 else ProviderStatus.TEMPORARY_ERROR
            error = f"HTTP_{code}"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            status, error = ProviderStatus.TEMPORARY_ERROR, "INVALID_RESPONSE_OR_NETWORK"
        self.last_error = error
        return SearchOutcome(status=status, error=error)


class AliExpressAffiliateProvider(LiveProvider):
    name = "ALIEXPRESS"
    required_fields = ("aliexpress_app_key", "aliexpress_app_secret")

    @staticmethod
    def sign(params: dict[str, str], secret: str) -> str:
        # TOP sign_method=hmac means HMAC-MD5, not HMAC-SHA256.
        payload = "".join(k + str(params[k]) for k in sorted(params) if k != "sign")
        return hmac.new(secret.encode(), payload.encode(), hashlib.md5).hexdigest().upper()

    async def _search(self, client, query, limit):
        s = self.settings
        params = {"method": "aliexpress.affiliate.product.query", "app_key": s.aliexpress_app_key,
                  "sign_method": "hmac", "timestamp": datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S"),
                  "format": "json", "v": "2.0", "keywords": query, "page_no": "1", "page_size": str(limit),
                  "target_currency": s.aliexpress_target_currency, "target_language": s.aliexpress_target_language,
                  "ship_to_country": s.aliexpress_ship_to_country}
        if s.aliexpress_tracking_id:
            params["tracking_id"] = s.aliexpress_tracking_id
        params["sign"] = self.sign(params, s.aliexpress_app_secret)
        response = await client.post("https://eco.taobao.com/router/rest", data=params)
        response.raise_for_status()
        data = response.json()
        if "error_response" in data:
            code = str(data["error_response"].get("code", ""))
            status = ProviderStatus.AUTH_ERROR if code in {"25", "26", "27", "29", "40", "41"} else ProviderStatus.RATE_LIMITED if code in {"7", "15"} else ProviderStatus.TEMPORARY_ERROR
            raise ProviderFailure(status, "ALIEXPRESS_API_ERROR")
        result = data["aliexpress_affiliate_product_query_response"]["resp_result"]
        if str(result.get("resp_code")) != "200":
            raise ProviderFailure(ProviderStatus.TEMPORARY_ERROR, "ALIEXPRESS_SEARCH_REJECTED")
        products = (result.get("result") or {}).get("products") or {}
        rows = products.get("product", []) if isinstance(products, dict) else products
        return [self.normalize(row) for row in rows if row.get("product_title")]

    @staticmethod
    def normalize(row):
        target = number(row.get("target_sale_price"))
        currency = row.get("target_sale_price_currency") if target is not None else row.get("sale_price_currency")
        original_key = "target_original_price" if target is not None else "original_price"
        original = number(row.get(original_key)) if row.get(original_key + "_currency") == currency else None
        return ListingObservation(
            marketplace="ALIEXPRESS", external_product_id=str(row["product_id"]) if row.get("product_id") is not None else None,
            title=row["product_title"], image_url=safe_url(row.get("product_main_image_url")),
            price=target if target is not None else number(row.get("sale_price")), currency=currency,
            original_price=original, seller=str(row["shop_id"]) if row.get("shop_id") is not None else None,
            product_url=safe_url(row.get("product_detail_url")), affiliate_url=safe_url(row.get("promotion_link")),
            # Affiliate search has no documented stock quantity, star rating or review count.
            availability="UNKNOWN", shipping_info={"description": row["ship_to_days"]} if row.get("ship_to_days") else None)


class EbayLiveProvider(LiveProvider):
    name = "EBAY"
    required_fields = ("ebay_client_id", "ebay_client_secret")

    def __init__(self, settings, transport=None):
        super().__init__(settings, transport)
        self._token = None
        self._token_expires = 0.0
        self._token_lock = asyncio.Lock()

    def health(self):
        return {**super().health(), "token_valid": bool(self._token and time.monotonic() < self._token_expires)}

    async def _access_token(self, client):
        async with self._token_lock:
            if self._token and time.monotonic() < self._token_expires:
                return self._token
            response = await client.post("https://api.ebay.com/identity/v1/oauth2/token",
                auth=(self.settings.ebay_client_id, self.settings.ebay_client_secret),
                data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"})
            if response.status_code == 400:
                raise ProviderFailure(ProviderStatus.AUTH_ERROR, "EBAY_TOKEN_REJECTED")
            response.raise_for_status()
            payload = response.json()
            self._token = payload["access_token"]
            self._token_expires = time.monotonic() + max(0, int(payload["expires_in"]) - 60)
            return self._token

    async def _search(self, client, query, limit):
        for attempt in range(2):
            token = await self._access_token(client)
            headers = {"Authorization": "Bearer " + token, "X-EBAY-C-MARKETPLACE-ID": self.settings.ebay_marketplace_id}
            if self.settings.ebay_affiliate_campaign_id:
                context = "affiliateCampaignId=" + quote(self.settings.ebay_affiliate_campaign_id, safe="")
                if self.settings.ebay_affiliate_reference_id:
                    context += ",affiliateReferenceId=" + quote(self.settings.ebay_affiliate_reference_id, safe="")
                headers["X-EBAY-C-ENDUSERCTX"] = context
            response = await client.get("https://api.ebay.com/buy/browse/v1/item_summary/search",
                headers=headers, params={"q": query, "limit": limit, "filter": "buyingOptions:{FIXED_PRICE}"})
            if response.status_code == 401 and attempt == 0:
                self._token, self._token_expires = None, 0
                continue
            response.raise_for_status()
            payload = response.json()
            if payload.get("errors"):
                raise ProviderFailure(ProviderStatus.TEMPORARY_ERROR, "EBAY_SEARCH_REJECTED")
            return [self.normalize(row) for row in payload.get("itemSummaries", []) if row.get("title")]

    @staticmethod
    def normalize(row):
        price = row.get("price") or {}
        availability = "UNKNOWN"
        for estimate in row.get("estimatedAvailabilities", []):
            status = estimate.get("estimatedAvailabilityStatus")
            if status == "OUT_OF_STOCK" or estimate.get("estimatedAvailableQuantity") == 0:
                availability = "UNAVAILABLE"
                break
            if status == "IN_STOCK":
                availability = "AVAILABLE"
        if row.get("itemEndDate") and aware(datetime.fromisoformat(row["itemEndDate"].replace("Z", "+00:00"))) <= utcnow():
            availability = "UNAVAILABLE"
        original = (row.get("marketingPrice") or {}).get("originalPrice") or {}
        return ListingObservation(marketplace="EBAY", external_product_id=row.get("itemId"), title=row["title"],
            image_url=safe_url((row.get("image") or {}).get("imageUrl")), price=number(price.get("value")),
            currency=price.get("currency"), original_price=number(original.get("value")) if original.get("currency") == price.get("currency") else None,
            seller=(row.get("seller") or {}).get("username"), product_url=safe_url(row.get("itemWebUrl")),
            affiliate_url=safe_url(row.get("itemAffiliateWebUrl")), availability=availability,
            shipping_info={"options": row["shippingOptions"]} if row.get("shippingOptions") else None)


class AmazonPendingProvider(LiveProvider):
    name = "AMAZON"
    implementation = "NOT_IMPLEMENTED"
    required_fields = ("amazon_creators_client_id", "amazon_creators_client_secret", "amazon_partner_tag")


class CoupangPendingProvider(LiveProvider):
    name = "COUPANG"
    implementation = "NOT_IMPLEMENTED"
    required_fields = ("coupang_partners_access_key", "coupang_partners_secret_key")


@lru_cache(maxsize=1)
def get_live_providers():
    from app.marketplace.providers import EbayBrowseProvider
    settings = get_settings()
    return {p.name: p for p in (AliExpressAffiliateProvider(settings), EbayBrowseProvider(settings), AmazonPendingProvider(settings), CoupangPendingProvider(settings))}
