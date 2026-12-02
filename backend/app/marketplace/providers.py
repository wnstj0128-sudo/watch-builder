from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.core.config import Settings
from app.marketplace.live import AliExpressAffiliateProvider, EbayLiveProvider
from app.marketplace.dto import SearchOutcome


@dataclass(frozen=True)
class ProviderProduct:
    external_product_id: str
    title: str
    product_url: str
    price: Decimal | None = None
    currency: str = "KRW"
    image_url: str | None = None
    brand: str | None = None
    model: str | None = None
    specifications: dict | None = None
    stock_status: str = "UNKNOWN"
    market_region: str | None = None
    ships_to_korea: bool | None = None
    domestic_shipping: bool = False
    shipping_origin: str | None = None


@dataclass(frozen=True)
class ProviderCapabilities:
    supports_search: bool = False
    supports_product_detail: bool = False
    supports_image: bool = False
    supports_price: bool = False
    supports_stock: bool = False
    supports_shipping: bool = False
    supports_korea_shipping: bool = False
    supports_affiliate: bool = False
    supports_product_url: bool = False


class LegacyMarketplaceProvider(Protocol):
    @property
    def status(self) -> str: ...
    @property
    def capabilities(self) -> ProviderCapabilities: ...
    async def search_products(self, query: str) -> list[ProviderProduct]: ...
    async def get_product(self, external_product_id: str) -> ProviderProduct | None: ...
    async def get_offers(self, external_product_id: str) -> list[ProviderProduct]: ...
    async def refresh_offer(self, product: ProviderProduct) -> ProviderProduct: ...


class MarketplaceProvider(Protocol):
    """Live search contract; legacy manual/import product DTOs remain supported."""
    name: str
    implementation: str

    @property
    def configured(self) -> bool: ...
    def health(self) -> dict: ...
    async def search_products(self, query: str, *, watch=None, part_type=None, limit: int = 20) -> SearchOutcome: ...


class ManualProvider:
    """MVP provider: products are managed through seed/admin APIs, with no external secrets."""

    status = "ENABLED"
    capabilities = ProviderCapabilities(
        supports_product_detail=True,
        supports_image=True,
        supports_price=True,
        supports_stock=True,
        supports_shipping=True,
        supports_korea_shipping=True,
        supports_product_url=True,
    )

    async def search_products(self, query: str) -> list[ProviderProduct]:
        return []

    async def get_product(self, external_product_id: str) -> ProviderProduct | None:
        return None

    async def get_offers(self, external_product_id: str) -> list[ProviderProduct]:
        return []

    async def refresh_offer(self, product: ProviderProduct) -> ProviderProduct:
        return product


class AmazonCreatorsProvider(ManualProvider):
    """Backend-only adapter boundary. Network calls stay disabled without complete credentials."""

    def __init__(self, settings: Settings):
        self._enabled = all((settings.amazon_creators_client_id, settings.amazon_creators_client_secret, settings.amazon_partner_tag))

    capabilities = ProviderCapabilities(
        supports_search=True,
        supports_product_detail=True,
        supports_image=True,
        supports_price=True,
        supports_stock=True,
        supports_shipping=True,
        supports_affiliate=True,
        supports_product_url=True,
    )

    @property
    def status(self) -> str:
        return "DISABLED_ACTIVATION_REQUIRED" if self._enabled else "DISABLED_NO_CREDENTIALS"

    async def search_products(self, query: str) -> list[ProviderProduct]:
        return []


class EbayBrowseProvider(EbayLiveProvider, ManualProvider):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._enabled = all((settings.ebay_client_id, settings.ebay_client_secret))

    capabilities = ProviderCapabilities(
        supports_search=True,
        supports_product_detail=True,
        supports_image=True,
        supports_price=True,
        supports_stock=True,
        supports_shipping=True,
        supports_korea_shipping=True,
        supports_product_url=True,
    )

    @property
    def status(self) -> str:
        # Preserve the legacy admin contract; live search has explicit outcome status.
        return "CONFIGURED" if self._enabled else "DISABLED_NO_CREDENTIALS"


class KoreanMarketplaceProvider(ManualProvider):
    """Boundary for a contracted Korean API/feed; disabled until supplied."""

    status = "DISABLED_NO_AUTHORIZED_FEED"
    capabilities = ProviderCapabilities(
        supports_search=True,
        supports_product_detail=True,
        supports_image=True,
        supports_price=True,
        supports_stock=True,
        supports_shipping=True,
        supports_korea_shipping=True,
        supports_affiliate=True,
        supports_product_url=True,
    )


class MerchantFeedProvider(ManualProvider):
    status = "ENABLED_REVIEW_GATED"


class SellerFeedProvider(ManualProvider):
    status = "ENABLED_REVIEW_GATED"


class OfficialStoreProvider(ManualProvider):
    status = "ENABLED_REVIEW_GATED"


class AdminVerifiedProvider(ManualProvider):
    status = "ENABLED_REVIEW_GATED"
