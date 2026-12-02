from sqlalchemy import func, select

from app.core.config import get_settings
from app.models.entities import (
    Brand,
    MarketplaceOffer,
    Watch,
    WatchDataSource,
    WatchMedia,
)
from app.models.enums import (
    IngestionStatus,
    MediaStatus,
    OfferLifecycleStatus,
    RightsStatus,
    SourceType,
    SourceVerificationStatus,
    VerificationStatus,
    WatchPublicationStatus,
)
from app.services.master_brands import MasterBrandService
from app.services.publication import CatalogPublicationService
from app.importers.normalization import normalize_watch_query


def test_master_brand_scope_is_complete_unicode_safe_and_idempotent(db_session):
    service = MasterBrandService(db_session)
    assert len(service.scope_names()) == 527
    assert len(set(service.scope_names())) == 527

    first = service.sync()
    second = service.sync()
    assert first.provided_names == 527
    assert first.canonical_brands == 525
    assert second.created_brands == 0
    assert db_session.scalar(
        select(func.count(Brand.id)).where(Brand.master_scope.is_(True))
    ) == 525

    seiko = db_session.scalar(select(Brand).where(Brand.canonical_name == "Seiko"))
    assert seiko is not None
    assert seiko.korean_name == "세이코"
    assert {alias.alias for alias in seiko.aliases} >= {"Seiko", "세이코"}


def test_korean_brand_alias_can_find_existing_watch(client, db_session):
    MasterBrandService(db_session).sync()
    response = client.get("/api/v1/watches/search", params={"q": "세이코"})
    assert response.status_code == 200
    assert {item["model_name"] for item in response.json()["data"]} >= {
        "SKX007",
        "SKX009",
    }


def test_short_brand_name_does_not_consume_dw_model_prefix():
    assert normalize_watch_query("DW-5600E", ("D", "Seiko")) == "DW5600E"


def test_publication_does_not_require_watch_media(db_session):
    watch = db_session.scalar(select(Watch).where(Watch.model_name == "SKX007"))
    watch.verification_status = VerificationStatus.VERIFIED
    watch.data_sources.append(
        WatchDataSource(
            field_name="model_identity",
            value="Seiko SKX007",
            source_type=SourceType.MANUFACTURER,
            source_name="Official catalog",
            source_url="https://manufacturer.example.test/skx007",
            verification_status=SourceVerificationStatus.OFFICIAL_SOURCE,
            ingestion_status=IngestionStatus.VERIFIED,
        )
    )
    media = WatchMedia(
        image_url="https://media.example.test/skx007.jpg",
        source_type=SourceType.LICENSED_PROVIDER,
        source_name="Licensed feed",
        source_url="https://media.example.test/license/skx007",
        rights_status=RightsStatus.APPROVED,
        image_status=MediaStatus.ACTIVE,
        is_primary=True,
    )
    watch.media.append(media)
    db_session.flush()

    service = CatalogPublicationService(db_session)
    assert service.refresh_watch(watch).publishable is True
    assert watch.publication_status == WatchPublicationStatus.PUBLISHABLE

    media.rights_status = RightsStatus.REVIEW_REQUIRED
    decision = service.refresh_watch(watch)
    assert decision.publishable is True
    assert decision.status == WatchPublicationStatus.PUBLISHABLE


def test_default_runtime_excludes_sample_catalog(client, monkeypatch):
    monkeypatch.setenv("INCLUDE_SAMPLE_DATA", "false")
    get_settings.cache_clear()
    response = client.get("/api/v1/watches/search", params={"q": "SKX007"})
    assert response.status_code == 200
    assert response.json()["data"] == []


def test_domestic_offer_is_ranked_before_foreign_offer(client, db_session):
    offers = db_session.scalars(
        select(MarketplaceOffer).order_by(MarketplaceOffer.id)
    ).all()
    domestic, foreign = offers[:2]
    domestic.market_region = "KR"
    domestic.domestic_shipping = True
    domestic.ships_to_korea = True
    domestic.lifecycle_status = OfferLifecycleStatus.ACTIVE_URL_ONLY
    foreign.market_region = "US"
    foreign.domestic_shipping = False
    foreign.ships_to_korea = True
    foreign.lifecycle_status = OfferLifecycleStatus.ACTIVE_VERIFIED
    db_session.commit()

    payload = client.get(f"/api/v1/parts/{domestic.part_id}/offers").json()["data"]
    assert payload[0]["id"] == domestic.id
    assert payload[0]["market_region"] == "KR"
    assert payload[0]["domestic_shipping"] is True
