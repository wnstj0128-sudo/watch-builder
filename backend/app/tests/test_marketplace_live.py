"""Transport fixtures are test-only; no synthetic listings are inserted into runtime DBs."""
import asyncio
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.marketplace.candidates import generate_queries, parse_title, score_candidate
from app.marketplace.dto import ListingObservation, ProviderStatus, SearchOutcome, deduplicate, purchase_url_allowed, utcnow
from app.marketplace.live import AliExpressAffiliateProvider, EbayLiveProvider, AmazonPendingProvider, CoupangPendingProvider
from app.models.entities import MarketplaceListing, MarketplaceListingClick, MarketplaceSearchCache, Watch, WatchAlias
from app.models.enums import AliasType
from app.services.marketplace_search import MarketplaceSearchService


def settings(**kwargs):
    return Settings(_env_file=None, database_backend="database_url", database_url="sqlite://", **kwargs)


def observation(id="test-only-1", marketplace="EBAY", **kwargs):
    return ListingObservation(marketplace=marketplace, external_product_id=id,
        title=kwargs.pop("title", "22mm Bracelet for Seiko SKX007 SKX009"),
        product_url=kwargs.pop("product_url", "https://www.ebay.com/itm/test-only-1"), **kwargs)


@pytest.fixture
def watch(db_session):
    w = db_session.scalar(select(Watch).where(Watch.model_name == "SKX007"))
    if not any(a.normalized_alias == "SKX007" for a in w.aliases):
        w.aliases.append(WatchAlias(brand_id=w.brand_id, alias="SKX007", normalized_alias="SKX007", alias_type=AliasType.REFERENCE))
    db_session.flush()
    return w


class StubProvider:
    implementation = "IMPLEMENTED"
    configured = True

    def __init__(self, name="EBAY", outcome=None):
        self.name = name
        self.outcome = outcome or SearchOutcome(status=ProviderStatus.OK, items=[observation()])
        self.calls = 0

    async def search_products(self, query, **kwargs):
        self.calls += 1
        await asyncio.sleep(0)
        return self.outcome

    def health(self):
        return {"provider": self.name, "implementation": self.implementation, "status": "CONFIGURED"}


@pytest.mark.parametrize("provider", [AliExpressAffiliateProvider, EbayLiveProvider, AmazonPendingProvider, CoupangPendingProvider])
def test_provider_not_configured_does_not_call_network(provider):
    def fail(request):
        pytest.fail("Missing credentials must not trigger network calls")
    p = provider(settings(), httpx.MockTransport(fail))
    result = asyncio.run(p.search_products("Seiko SKX007 bezel"))
    assert result.status == "NOT_CONFIGURED"
    assert result.items == []


def test_aliexpress_official_top_request_and_normalization():
    def handle(request):
        assert str(request.url) == "https://eco.taobao.com/router/rest"
        fields = parse_qs(request.content.decode())
        assert fields["method"] == ["aliexpress.affiliate.product.query"]
        assert fields["sign_method"] == ["hmac"]
        assert fields["tracking_id"] == ["test-tracking"]
        assert len(fields["sign"][0]) == 32
        assert "app_secret" not in fields
        return httpx.Response(200, json={"aliexpress_affiliate_product_query_response": {"resp_result": {
            "resp_code": 200, "result": {"products": {"product": [{
                "product_id": 123, "product_title": "Bezel for Seiko SKX007", "target_sale_price": "24.90",
                "target_sale_price_currency": "USD", "product_main_image_url": "https://ae01.alicdn.com/test-only.jpg",
                "product_detail_url": "https://www.aliexpress.com/item/test-only.html",
                "promotion_link": "https://s.click.aliexpress.com/e/test-only", "evaluate_rate": "92.1%", "shop_id": 7,
            }]}}}}})
    p = AliExpressAffiliateProvider(settings(aliexpress_app_key="test-key", aliexpress_app_secret="test-secret", aliexpress_tracking_id="test-tracking"), httpx.MockTransport(handle))
    result = asyncio.run(p.search_products("SKX007 bezel"))
    item = result.items[0]
    assert result.status == "OK"
    assert (item.external_product_id, item.price, item.currency, item.seller) == ("123", 24.9, "USD", "7")
    assert item.purchase_url == item.affiliate_url
    assert item.rating is None and item.review_count is None and item.availability == "UNKNOWN"


def test_ebay_application_token_reused_and_affiliate_header():
    calls = []
    def handle(request):
        calls.append(request.url.path)
        if "oauth2/token" in request.url.path:
            assert request.headers["authorization"].startswith("Basic ")
            assert parse_qs(request.content.decode())["grant_type"] == ["client_credentials"]
            return httpx.Response(200, json={"access_token": "test-token", "expires_in": 7200})
        assert request.headers["authorization"] == "Bearer test-token"
        assert request.headers["x-ebay-c-enduserctx"] == "affiliateCampaignId=test-campaign"
        return httpx.Response(200, json={"itemSummaries": [{"itemId": "v1|123|0", "title": "SKX007 bezel",
            "price": {"value": "19.99", "currency": "USD"}, "seller": {"username": "test-seller", "feedbackScore": 123},
            "image": {"imageUrl": "https://i.ebayimg.com/test-only.jpg"},
            "itemWebUrl": "https://www.ebay.com/itm/test-only", "itemAffiliateWebUrl": "https://www.ebay.com/itm/test-only?campid=test"}]})
    p = EbayLiveProvider(settings(ebay_client_id="test-id", ebay_client_secret="test-secret", ebay_affiliate_campaign_id="test-campaign"), httpx.MockTransport(handle))
    async def run():
        first = await p.search_products("SKX007 bezel")
        second = await p.search_products("Seiko SKX007 bezel")
        return first, second
    first, second = asyncio.run(run())
    assert first.status == second.status == "OK"
    assert calls.count("/identity/v1/oauth2/token") == 1
    item = first.items[0]
    assert item.price == 19.99 and item.image_url is not None and item.seller == "test-seller"
    assert item.purchase_url.endswith("campid=test") and item.review_count is None


def test_provider_timeout_is_sanitized():
    def handle(request):
        raise httpx.ReadTimeout("secret should not escape", request=request)
    p = AliExpressAffiliateProvider(settings(aliexpress_app_key="test", aliexpress_app_secret="secret"), httpx.MockTransport(handle))
    outcome = asyncio.run(p.search_products("SKX007 bezel"))
    assert outcome.status == "TEMPORARY_ERROR" and outcome.error == "TIMEOUT"
    assert "secret" not in outcome.model_dump_json()


def test_query_generator_uses_aliases_and_category_specs(watch):
    queries = generate_queries(watch, "BRACELET")
    assert "Seiko SKX007 bracelet" in queries
    assert "SKX007 bracelet 22mm" in queries
    assert any(watch.reference_number in q for q in queries)
    assert len(queries) == len(set(queries))
    assert "22mm watch strap" in generate_queries(watch, "STRAP")
    assert "SKX007 sapphire crystal" in generate_queries(watch, "CRYSTAL")
    assert "SKX007 coin edge bezel" in generate_queries(watch, "BEZEL")


def test_title_parser_extracts_only_stated_values():
    p = parse_title("22mm Stainless Steel Jubilee Bracelet For Seiko SKX007 SKX009 Silver")
    assert p.part_type == "BRACELET" and p.lug_width_mm == 22
    assert set(p.references) == {"SKX007", "SKX009"}
    assert p.material == "stainless steel" and p.color == "silver"
    assert p.diameter_mm is None and p.thickness_mm is None
    assert parse_title("18mm 20mm 22mm universal strap").lug_width_mm is None


@pytest.mark.parametrize("title,category,status", [
    ("22mm Bracelet for Seiko SKX007 SKX009", "BRACELET", "PROBABLE"),
    ("Universal 22mm Bracelet", "BRACELET", "UNKNOWN"),
    ("20mm Bracelet for Seiko SKX007", "BRACELET", "INCOMPATIBLE"),
    ("22mm watch strap", "STRAP", "PROBABLE"),
    ("Crystal for SKX007", "CRYSTAL", "PROBABLE"),
    ("Crystal", "CRYSTAL", "UNKNOWN"),
    ("Bracelet for SKX0070", "BRACELET", "UNKNOWN"),
    ("Bezel not for SKX007", "BEZEL", "INCOMPATIBLE"),
    ("22mm watch strap", "BEZEL", "INCOMPATIBLE"),
])
def test_candidate_scoring_never_confirms_title(watch, title, category, status):
    result = score_candidate(watch, title, category)
    assert result["compatibility_status"] == status
    assert 0 <= result["compatibility_score"] <= 1


def test_dedup_by_external_id_then_url_then_title():
    original = observation()
    duplicate = original.model_copy(update={"title": "Different query title"})
    assert len(deduplicate([original, duplicate])) == 1
    one = observation(id=None, product_url="https://www.ebay.com/itm/test-only?utm_source=a")
    two = observation(id=None, product_url="https://www.ebay.com/itm/test-only?utm_source=b")
    assert len(deduplicate([one, two])) == 1
    assert len(deduplicate([observation(id=None, product_url=None), observation(id=None, product_url=None)])) == 1


def test_affiliate_priority_and_direct_fallback():
    assert observation(affiliate_url="https://www.ebay.com/itm/test-only?campid=x").purchase_url.endswith("campid=x")
    assert observation().purchase_url == observation().product_url
    assert not purchase_url_allowed("https://ebay.com.evil.test/itm/1", "EBAY")
    assert not purchase_url_allowed("javascript:alert(1)", "EBAY")


def test_one_provider_failure_preserves_success_and_durable_cache(db_session, watch):
    ebay = StubProvider()
    failed = StubProvider("ALIEXPRESS", SearchOutcome(status=ProviderStatus.TEMPORARY_ERROR, error="TIMEOUT"))
    service = MarketplaceSearchService(db_session, {"EBAY": ebay, "ALIEXPRESS": failed})
    first = asyncio.run(service.search(watch, "BRACELET"))
    calls = ebay.calls
    second = asyncio.run(MarketplaceSearchService(db_session, service.providers).search(watch, "BRACELET"))
    assert first["providers"] == {"ebay": "OK", "aliexpress": "TEMPORARY_ERROR"}
    assert len(first["results"]) == len(second["results"]) == 1
    assert ebay.calls == calls
    assert db_session.scalar(select(func.count(MarketplaceListing.id))) == 1
    assert first["results"][0]["part_id"] is None


def test_stale_cache_is_labelled_and_unavailable_is_hidden(db_session, watch):
    ebay = StubProvider()
    service = MarketplaceSearchService(db_session, {"EBAY": ebay})
    asyncio.run(service.search(watch, "BRACELET"))
    row = db_session.scalar(select(MarketplaceListing))
    cache = db_session.scalar(select(MarketplaceSearchCache))
    row.last_checked_at = utcnow() - timedelta(days=2)
    cache.expires_at = utcnow() - timedelta(hours=1)
    ebay.outcome = SearchOutcome(status=ProviderStatus.TEMPORARY_ERROR, error="TIMEOUT")
    db_session.commit()
    result = asyncio.run(service.search(watch, "BRACELET"))
    assert result["results"][0]["freshness"] == "STALE"
    row.availability = "UNAVAILABLE"
    db_session.commit()
    assert asyncio.run(service.search(watch, "BRACELET"))["results"] == []
    assert db_session.get(MarketplaceListing, row.id) is not None


def test_new_unavailable_observation_updates_without_deleting_history(db_session, watch):
    service = MarketplaceSearchService(db_session, {})
    id = service._upsert(observation(availability="AVAILABLE"))
    service._upsert(observation(availability="UNAVAILABLE", last_checked_at=utcnow() + timedelta(seconds=1)))
    listing = db_session.get(MarketplaceListing, id)
    assert listing.availability == "UNAVAILABLE"
    assert listing.last_seen_available_at is not None
    assert service._result(watch, "BRACELET", listing) is None


def test_endpoint_click_tracking_and_no_credentials(client, db_session, watch, monkeypatch):
    providers = {"EBAY": StubProvider()}
    monkeypatch.setattr("app.services.marketplace_search.get_live_providers", lambda: providers)
    response = client.get(f"/api/v1/watches/{watch.id}/marketplace", params={"part_type": "bracelet"})
    assert response.status_code == 200
    item = response.json()["data"]["results"][0]
    click = client.post(f"/api/v1/marketplace/listings/{item['listing_id']}/click", json={"watch_id": watch.id, "part_type": "BRACELET"})
    assert click.status_code == 200
    assert click.json()["data"]["purchase_url"] == item["purchase_url"]
    event = db_session.scalar(select(MarketplaceListingClick))
    assert (event.watch_id, event.part_type, event.purchase_url_type) == (watch.id, "BRACELET", "DIRECT")
    assert client.get(f"/api/v1/watches/{watch.id}/marketplace?part_type=invalid").status_code == 422
    assert client.get(f"/api/v1/watches/{watch.id}/marketplace?part_type=STRAP&min_price=10").status_code == 422


def test_ebay_end_date_and_stock_are_not_fabricated():
    row = {"itemId": "test", "title": "SKX007 bezel", "itemWebUrl": "https://www.ebay.com/itm/test-only"}
    assert EbayLiveProvider.normalize(row).availability == "UNKNOWN"
    assert EbayLiveProvider.normalize({**row, "itemEndDate": "2020-01-01T00:00:00Z"}).availability == "UNAVAILABLE"
    assert EbayLiveProvider.normalize({**row, "estimatedAvailabilities": [{"estimatedAvailabilityStatus": "OUT_OF_STOCK"}]}).availability == "UNAVAILABLE"


def test_provider_budget_preserves_already_received_results(db_session, watch):
    class SlowSecondQuery(StubProvider):
        async def search_products(self, query, **kwargs):
            self.calls += 1
            if self.calls > 1:
                await asyncio.sleep(10)
            return self.outcome
    provider = SlowSecondQuery()
    service = MarketplaceSearchService(db_session, {"EBAY": provider})
    service.settings = service.settings.model_copy(update={"marketplace_provider_budget_seconds": 0.02})
    result = asyncio.run(service.search(watch, "BRACELET"))
    assert result["providers"]["ebay"] == "PARTIAL"
    assert len(result["results"]) == 1


def test_same_search_is_not_issued_twice_concurrently(db_session, watch):
    provider = StubProvider()
    service = MarketplaceSearchService(db_session, {"EBAY": provider})
    async def run():
        return await asyncio.gather(service.search(watch, "BRACELET"), service.search(watch, "BRACELET"))
    responses = asyncio.run(run())
    assert provider.calls == service.settings.marketplace_queries_per_search
    assert any(r["providers"]["ebay"] == "OK" for r in responses)
    assert db_session.scalar(select(func.count(MarketplaceSearchCache.id))) == 1


def test_filtering_currency_sort_and_no_cross_currency_price_comparison(db_session, watch):
    provider = StubProvider(outcome=SearchOutcome(status=ProviderStatus.OK, items=[
        observation(id="a", price=30, currency="USD", title="Black rubber strap 22mm"),
        observation(id="b", price=10, currency="USD", title="Blue leather strap 22mm"),
        observation(id="c", price=15000, currency="KRW", title="Black rubber strap 22mm"),
    ]))
    service = MarketplaceSearchService(db_session, {"EBAY": provider})
    result = asyncio.run(service.search(watch, "STRAP", currency="USD", min_price=20, material=["rubber"], color=["black"]))
    assert [r["external_product_id"] for r in result["results"]] == ["a"]
    result = asyncio.run(service.search(watch, "STRAP", sort="PRICE_ASC"))
    assert result["price_sort_grouped_by_currency"] is True
    assert [r["price"] for r in result["results"] if r["currency"] == "USD"] == [10, 30]


def test_unknown_stock_and_old_legacy_offers_report_freshness(client, db_session):
    from app.models.entities import MarketplaceOffer
    from app.models.enums import OfferLifecycleStatus
    offer = db_session.scalar(select(MarketplaceOffer))
    offer.last_checked_at = utcnow() - timedelta(days=20)
    offer.lifecycle_status = OfferLifecycleStatus.ACTIVE_VERIFIED
    db_session.commit()
    response = client.get(f"/api/v1/parts/{offer.part_id}/offers")
    item = next(r for r in response.json()["data"] if r["id"] == offer.id)
    assert item["freshness"] == "STALE"


def test_unconfigured_endpoint_is_explicit_without_creating_fake_data(client, db_session, watch, monkeypatch):
    providers = {p.name: p for p in [AliExpressAffiliateProvider(settings()), EbayLiveProvider(settings()), AmazonPendingProvider(settings()), CoupangPendingProvider(settings())]}
    monkeypatch.setattr("app.services.marketplace_search.get_live_providers", lambda: providers)
    result = client.get(f"/api/v1/watches/{watch.id}/marketplace?part_type=BEZEL").json()["data"]
    assert set(result["providers"].values()) == {"NOT_CONFIGURED"}
    assert result["results"] == []
    assert db_session.scalar(select(func.count(MarketplaceListing.id))) == 0


def test_only_reviewed_linked_part_evidence_can_confirm_listing(db_session, watch):
    from app.models.entities import Compatibility, CompatibilityEvidence, Part
    from app.models.enums import CompatibilityStatus, EvidenceType, VerificationMethod, VerificationStatus
    part = db_session.scalar(select(Part).where(Part.category == "BRACELET"))
    compatibility = db_session.scalar(select(Compatibility).where(Compatibility.watch_id == watch.id, Compatibility.part_id == part.id))
    service = MarketplaceSearchService(db_session, {})
    id = service._upsert(observation())
    listing = db_session.get(MarketplaceListing, id)
    listing.part_id = part.id
    part.verification_status = VerificationStatus.REVIEWED
    assert service._result(watch, "BRACELET", listing)["compatibility_status"] != "CONFIRMED"
    compatibility.compatibility_status = CompatibilityStatus.VERIFIED
    compatibility.verification_method = VerificationMethod.MANUAL_REVIEW
    compatibility.evidence_source = "https://manufacturer.example.test/fitment"
    compatibility.verified_at = utcnow()
    assert service._result(watch, "BRACELET", listing)["compatibility_status"] != "CONFIRMED"
    compatibility.evidence.append(CompatibilityEvidence(evidence_type=EvidenceType.MANUAL_TEST,
        source_name="Test review", source_url="https://manufacturer.example.test/fitment", note="Test evidence", verified_at=utcnow()))
    db_session.flush()
    assert service._result(watch, "BRACELET", listing)["compatibility_status"] == "CONFIRMED"
