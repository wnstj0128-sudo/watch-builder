import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.importers.normalization import normalize_identifier, normalize_part_number, normalize_watch_query
from app.importers.part import PartImportRecord, PartImporter
from app.importers.watch import WatchImportRecord, WatchImporter
from app.importers.watch.base import WatchMediaInput
from app.importers.watch.providers import (
    OrientOfficialCatalogProvider,
    SeikoOfficialCatalogProvider,
    TissotOfficialCatalogProvider,
)
from app.marketplace.providers import AmazonCreatorsProvider, EbayBrowseProvider, ManualProvider, ProviderProduct
from app.models.entities import (
    Compatibility, CompatibilityEvidence, ExternalProduct, Marketplace, MarketplaceOffer, Part, Watch,
)
from app.models.enums import (
    AliasType, CompatibilityStatus, EvidenceType, FitType, MappingStatus, OfferLifecycleStatus,
    OfferSourceType, PartCategory, RightsStatus, SourceType, StockStatus, VerificationMethod,
)
from app.services.external_product_mapping import ExternalProductMappingService
from app.services.offer_refresh import OfferRefreshService


def test_reference_normalization():
    assert normalize_identifier("SKX-007 K1") == "SKX007K1"
    assert normalize_watch_query("seiko skx 007", ("SEIKO",)) == "SKX007"
    assert normalize_part_number("MiLTAT", "SS-221820-B157") == "MILTAT:SS221820B157"


def test_official_provider_maps_explicit_fitment_specs(monkeypatch):
    orient_html = b"""
      <h1>RA-TEST01</h1><table>
      <tr><th>Movement</th><td>Mechanical</td></tr>
      <tr><th>Calibre Code</th><td>Cal.F6922</td></tr>
      <tr><th>Case Size (Width)</th><td>41.8 mm</td></tr>
      <tr><th>Strap Width</th><td>22 mm</td></tr>
      <tr><th>Dial Colour</th><td>Green</td></tr>
      <tr><th>Buckle</th><td>Deployment buckle</td></tr>
      <tr><th>Automatic</th><td>Yes</td></tr>
      <tr><th>Hand-Winding</th><td>Yes</td></tr>
      </table>
    """
    monkeypatch.setattr(
        OrientOfficialCatalogProvider,
        "_get",
        classmethod(lambda cls, url: orient_html),
    )
    orient = OrientOfficialCatalogProvider._parse_page(
        "https://orient-watch.com/en/orient/collection/test/RA-TEST01"
    )
    assert orient is not None
    assert orient["specifications"]["lug_width_mm"] == 22.0
    assert orient["specifications"]["dial_color"] == "Green"
    assert orient["specifications"]["buckle_type"] == "Deployment buckle"
    assert "Hand-Winding: Yes" in orient["specifications"]["functions_text"]

    seiko_html = b"""
      <h1>SRTEST1</h1>
      <dl>
      <dt>Case Size</dt><dd>Thickness: 13.4 mm Diameter: 42.5 mm Lug-to-lug: 46.0 mm</dd>
      <dt>Distance between lugs</dt><dd>22 mm</dd>
      <dt>Movement Type</dt><dd>Automatic with manual winding</dd>
      <dt>Caliber Number</dt><dd>4R36</dd>
      <dt>Band Material</dt><dd>Silicone</dd>
      <dt>Clasp</dt><dd>Pin buckle</dd>
      <dt>Dial Color</dt><dd>Black</dd>
      <dt>Features</dt><dd>Unidirectional rotating bezel Screw-down crown</dd>
      </dl>
    """
    monkeypatch.setattr(
        SeikoOfficialCatalogProvider,
        "_get",
        classmethod(lambda cls, url: seiko_html),
    )
    seiko = SeikoOfficialCatalogProvider._parse_page(
        "https://www.seikowatches.com/us-en/products/prospex/srtest1"
    )
    assert seiko is not None
    assert seiko["specifications"]["strap_type"] == "Silicone"
    assert seiko["specifications"]["buckle_type"] == "Pin buckle"
    assert seiko["specifications"]["bezel_type"] == "Unidirectional rotating bezel"
    assert seiko["specifications"]["crown_type"] == "Screw-down crown"

    tissot_html = b"""
      <script type="application/ld+json">
      {"@type":"Product","brand":{"name":"Tissot"},"mpn":"T123TEST","name":"Tissot Test"}
      </script>
      <p class="product-reference">T123TEST</p>
      <div class="ti-pdp-details-content" aria-label="Movement Quartz"></div>
      <div class="ti-pdp-details-content" aria-label="Width (mm) 40"></div>
      <div class="ti-pdp-details-content" aria-label="Case options Mineral bezel ring, Anti-clockwise rotating bezel, Screw-down crown and caseback"></div>
    """
    monkeypatch.setattr(
        TissotOfficialCatalogProvider,
        "_get",
        classmethod(lambda cls, url: tissot_html),
    )
    tissot = TissotOfficialCatalogProvider._parse_page(
        "https://www.tissotwatches.com/en-us/T123TEST.html"
    )
    assert tissot is not None
    assert tissot["specifications"]["bezel_type"] == "Anti-clockwise rotating bezel"
    assert tissot["specifications"]["crown_type"] == "Screw-down crown"


def test_watch_alias_search_and_duplicate_prevention(db_session, client):
    importer = WatchImporter(db_session)
    first = importer.import_record(WatchImportRecord(
        brand="SEIKO", model_name="SRPE55", reference_number="SRPE55K1", slug="seiko-srpe55",
        aliases=(("SRPE-55", AliasType.SEARCH_ALIAS), ("Seiko SRPE55", AliasType.SEARCH_ALIAS)),
    ))
    db_session.commit()
    again = importer.import_record(WatchImportRecord(
        brand="SEIKO", model_name="SRPE55", reference_number="SRPE55K1", slug="seiko-srpe55",
    ))
    db_session.commit()
    assert again.id == first.id
    for query in ("SRPE55", "srpe55", "SRPE-55", "Seiko SRPE55", "SRPE55K1"):
        response = client.get("/api/v1/watches/search", params={"q": query})
        assert response.status_code == 200
        assert response.json()["data"][0]["id"] == first.id


def test_media_rights_filtering(db_session, client):
    watch = WatchImporter(db_session).import_record(WatchImportRecord(
        brand="SEIKO", model_name="LICENSETEST", reference_number="LICENSETESTK1", slug="seiko-license-test",
        media=(
            WatchMediaInput(
                image_url="https://example.com/restricted.jpg", source_type=SourceType.MANUFACTURER,
                source_name="Manufacturer", source_url="https://example.com/product",
                rights_status=RightsStatus.RESTRICTED, is_primary=True,
            ),
            WatchMediaInput(
                image_url="https://example.com/approved.jpg", source_type=SourceType.LICENSED_PROVIDER,
                source_name="Licensed", source_url="https://example.com/license",
                rights_status=RightsStatus.APPROVED,
            ),
        ),
    ))
    db_session.commit()
    payload = client.get(f"/api/v1/watches/{watch.id}").json()["data"]
    assert payload["primary_image"]["image_url"].endswith("approved.jpg")
    assert "restricted.jpg" not in str(payload)

    # A reviewed re-import must repair stale metadata for the same canonical
    # image instead of silently preserving a broken derivative URL.
    WatchImporter(db_session).import_record(WatchImportRecord(
        brand="SEIKO", model_name="LICENSETEST", reference_number="LICENSETESTK1",
        slug="seiko-license-test",
        media=(WatchMediaInput(
            image_url="https://example.com/approved.jpg",
            thumbnail_url="https://example.com/approved-500.jpg",
            source_type=SourceType.LICENSED_PROVIDER,
            source_name="Licensed",
            source_url="https://example.com/license",
            rights_status=RightsStatus.APPROVED,
            is_primary=True,
        ),),
    ))
    db_session.commit()
    repaired = client.get(f"/api/v1/watches/{watch.id}").json()["data"]
    assert repaired["primary_image"]["thumbnail_url"].endswith("approved-500.jpg")


def test_local_review_media_can_be_exposed_without_restricted_media(db_session, client):
    settings = get_settings()
    previous = settings.local_allow_review_media
    settings.local_allow_review_media = True
    watch = WatchImporter(db_session).import_record(WatchImportRecord(
        brand="SEIKO", model_name="LOCALMEDIA", reference_number="LOCALMEDIAK1", slug="seiko-local-media",
        media=(
            WatchMediaInput(
                image_url="https://example.com/local-review.jpg", source_type=SourceType.LICENSED_PROVIDER,
                source_name="Candidate", source_url="https://example.com/source",
                rights_status=RightsStatus.REVIEW_REQUIRED, is_primary=True,
                rights_note="Imported candidate. Exactness score=7; manual review pending.",
            ),
            WatchMediaInput(
                image_url="https://example.com/local-restricted.jpg", source_type=SourceType.MANUFACTURER,
                source_name="Restricted", source_url="https://example.com/restricted",
                rights_status=RightsStatus.RESTRICTED,
            ),
        ),
    ))
    db_session.commit()
    try:
        payload = client.get(f"/api/v1/watches/{watch.id}").json()["data"]
        assert payload["primary_image"]["image_url"].endswith("local-review.jpg")
        assert "local-restricted.jpg" not in str(payload)
    finally:
        settings.local_allow_review_media = previous


def test_production_mode_excludes_sample_catalog(client):
    settings = get_settings()
    previous = settings.app_env
    settings.app_env = "production"
    try:
        assert client.get("/api/v1/watches").json()["data"] == []
    finally:
        settings.app_env = previous


def test_part_deduplication_and_external_mapping(db_session):
    record = PartImportRecord(
        manufacturer="MiLTAT", name="Reviewed Bracelet", manufacturer_part_number="ABC-123",
        category=PartCategory.BRACELET, official_product_url="https://example.com/official",
        source_type=SourceType.MANUFACTURER, source_url="https://example.com/official",
    )
    first = PartImporter(db_session).import_record(record)
    second = PartImporter(db_session).import_record(record)
    marketplace = Marketplace(name="Mapping Test", slug="mapping-test", base_url="https://example.com", active=True)
    db_session.add(marketplace); db_session.flush()
    product = ExternalProduct(
        marketplace=marketplace, external_product_id="external-1", raw_title="Any seller title",
        raw_brand="MiLTAT", raw_specs={"manufacturer_part_number": "ABC123"},
        raw_product_url="https://example.com/listing", mapping_status=MappingStatus.UNMAPPED,
    )
    db_session.add(product); db_session.flush()
    decision = ExternalProductMappingService(db_session).map(product)
    assert first.id == second.id == decision.part.id
    assert decision.status == MappingStatus.MAPPED
    assert decision.reason == "manufacturer_part_number_exact"


def test_marketplace_provider_normalization_and_disabled_state():
    product = ProviderProduct(external_product_id="1", title="Real listing", product_url="https://example.com")
    assert asyncio.run(ManualProvider().refresh_offer(product)) == product
    settings = Settings(
        amazon_creators_client_id="", amazon_creators_client_secret="", amazon_partner_tag="",
        ebay_client_id="", ebay_client_secret="",
    )
    assert AmazonCreatorsProvider(settings).status == "DISABLED_NO_CREDENTIALS"
    assert EbayBrowseProvider(settings).status == "DISABLED_NO_CREDENTIALS"
    assert asyncio.run(AmazonCreatorsProvider(settings).search_products("SKX007")) == []


def test_compatibility_evidence_and_stale_offer(db_session):
    watch = db_session.scalar(select(Watch))
    part = db_session.scalar(select(Part))
    compatibility = db_session.scalar(select(Compatibility).where(
        Compatibility.watch_id == watch.id, Compatibility.part_id == part.id
    ))
    if compatibility is None:
        compatibility = Compatibility(
            watch=watch, part=part, compatibility_status=CompatibilityStatus.VERIFIED,
            compatibility_score=100, verification_method=VerificationMethod.MANUAL_REVIEW,
            fit_type=FitType.DIRECT,
        )
        db_session.add(compatibility); db_session.flush()
    evidence = CompatibilityEvidence(
        compatibility=compatibility, evidence_type=EvidenceType.MANUAL_TEST,
        source_name="Bench test", source_url="https://example.com/evidence", note="Reviewed",
    )
    db_session.add(evidence)
    marketplace = db_session.scalar(select(Marketplace))
    offer = MarketplaceOffer(
        part=part, marketplace=marketplace, title="Stale real offer", currency="USD",
        product_url="https://example.com/offer", stock_status=StockStatus.UNKNOWN,
        source_type=OfferSourceType.MANUAL, is_sample=False,
        lifecycle_status=OfferLifecycleStatus.ACTIVE,
        last_checked_at=datetime.now(UTC) - timedelta(days=2),
    )
    db_session.add(offer); db_session.commit()
    assert evidence in compatibility.evidence
    assert offer in OfferRefreshService(db_session).stale_offers()
    OfferRefreshService(db_session).mark_broken(offer)
    assert offer.lifecycle_status == OfferLifecycleStatus.BROKEN


def test_invalid_and_ended_offer_redirects_are_blocked(db_session, client):
    part = db_session.scalar(select(Part))
    marketplace = db_session.scalar(select(Marketplace))
    invalid = MarketplaceOffer(
        part=part, marketplace=marketplace, title="Invalid", currency="USD",
        product_url="javascript:alert(1)", stock_status=StockStatus.UNKNOWN,
        source_type=OfferSourceType.MANUAL, is_sample=False,
        lifecycle_status=OfferLifecycleStatus.ACTIVE,
    )
    ended = MarketplaceOffer(
        part=part, marketplace=marketplace, title="Ended", currency="USD",
        product_url="https://example.com/ended", stock_status=StockStatus.OUT_OF_STOCK,
        source_type=OfferSourceType.MANUAL, is_sample=False,
        lifecycle_status=OfferLifecycleStatus.ENDED,
    )
    db_session.add_all((invalid, ended)); db_session.commit()
    assert client.get(f"/r/{invalid.id}", follow_redirects=False).status_code == 410
    assert invalid.lifecycle_status == OfferLifecycleStatus.BROKEN
    assert client.get(f"/r/{ended.id}", follow_redirects=False).status_code == 410
