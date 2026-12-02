import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import Settings
from app.models.entities import (
    ImportItem,
    MarketplaceOffer,
    MarketplaceOfferMedia,
    MissingPartDemand,
    MissingWatchDemand,
    Watch,
    WatchAlias,
    WatchDataSource,
)
from app.models.enums import (
    AliasType,
    ImportItemStatus,
    MediaStatus,
    OfferLifecycleStatus,
    RightsStatus,
    SourceType,
)


ADMIN_HEADERS = {"X-Admin-Key": "fixture-admin-key"}


def test_health_readiness_checks_database(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["data"] == {"status": "ready", "database": "ok"}


def test_admin_api_and_dashboard_require_authentication(client):
    assert client.get("/api/v1/admin/review/summary").status_code == 401
    assert client.get("/api/v1/admin/review/summary", headers=ADMIN_HEADERS).status_code == 200
    assert client.get("/admin").status_code == 401
    assert client.get("/admin", auth=("fixture-admin", "fixture-admin-password")).status_code == 200
    assert (
        client.get("/admin/catalog", auth=("fixture-admin", "fixture-admin-password")).status_code
        == 200
    )


def test_watch_import_stages_then_promotes_unverified(client, db_session):
    before = db_session.scalar(select(func.count(Watch.id)))
    response = client.post(
        "/api/v1/admin/imports",
        headers=ADMIN_HEADERS,
        json={
            "target_type": "WATCH",
            "source": "Licensed test feed",
            "source_type": "LICENSED_PROVIDER",
            "rows": [
                {
                    "brand": "Test Brand",
                    "model_name": "Service Model",
                    "reference_number": "SERVICE-001",
                    "source_url": "https://catalog.example.test/watches/service-001",
                    "specifications": {
                        "case_diameter_mm": 40,
                        "lug_width_mm": 20,
                    },
                }
            ],
        },
    )
    assert response.status_code == 201
    batch_id = response.json()["data"]["id"]
    item = client.get(
        f"/api/v1/admin/imports/{batch_id}/items", headers=ADMIN_HEADERS
    ).json()["data"][0]
    assert item["status"] == "REVIEW_REQUIRED"
    assert db_session.scalar(select(func.count(Watch.id))) == before

    approved = client.post(
        f"/api/v1/admin/imports/items/{item['id']}/approve",
        headers=ADMIN_HEADERS,
        json={"note": "Identity reviewed; specifications still pending"},
    )
    assert approved.status_code == 200
    imported = db_session.scalar(
        select(Watch).where(Watch.normalized_reference == "SERVICE001")
    )
    assert imported is not None
    assert imported.verification_status.value == "UNVERIFIED"
    source_fields = set(db_session.scalars(
        select(WatchDataSource.field_name).where(WatchDataSource.watch_id == imported.id)
    ).all())
    assert {"model_identity", "case_diameter_mm", "lug_width_mm"} <= source_fields
    assert db_session.get(ImportItem, item["id"]).status == ImportItemStatus.APPROVED


def test_part_import_requires_review_and_stays_unverified(client, db_session):
    response = client.post(
        "/api/v1/admin/imports",
        headers=ADMIN_HEADERS,
        json={
            "target_type": "PART",
            "source": "Merchant supplied catalog",
            "source_type": "SELLER",
            "rows": [
                {
                    "manufacturer": "Verified Candidate Maker",
                    "name": "Straight 20 mm leather strap candidate",
                    "manufacturer_part_number": "VCM-20-LTH",
                    "category": "STRAP",
                    "fit_scope": "UNIVERSAL",
                    "source_url": "https://merchant.example.test/products/vcm-20-lth",
                    "specifications": {"width_mm": 20, "material": "Leather"},
                }
            ],
        },
    )
    assert response.status_code == 201
    batch_id = response.json()["data"]["id"]
    item = client.get(
        f"/api/v1/admin/imports/{batch_id}/items", headers=ADMIN_HEADERS
    ).json()["data"][0]
    assert item["status"] == "REVIEW_REQUIRED"
    approved = client.post(
        f"/api/v1/admin/imports/items/{item['id']}/approve",
        headers=ADMIN_HEADERS,
        json={"note": "Source identity reviewed"},
    )
    assert approved.status_code == 200
    imported = db_session.get(ImportItem, item["id"]).candidate_part
    assert imported.verification_status.value == "UNVERIFIED"
    assert imported.fit_scope.value == "UNIVERSAL"


def test_alias_collision_is_scoped_per_watch(db_session):
    watches = db_session.scalars(select(Watch).order_by(Watch.id).limit(2)).all()
    assert len(watches) == 2
    for watch in watches:
        db_session.add(
            WatchAlias(
                watch_id=watch.id,
                brand_id=watch.brand_id,
                alias="Shared regional shorthand",
                normalized_alias="SHAREDREGIONALSHORTHAND",
                alias_type=AliasType.SEARCH_ALIAS,
            )
        )
    db_session.commit()
    aliases = db_session.scalars(
        select(WatchAlias).where(
            WatchAlias.normalized_alias == "SHAREDREGIONALSHORTHAND"
        )
    ).all()
    assert {item.watch_id for item in aliases} == {watches[0].id, watches[1].id}


def test_missing_watch_and_part_demand_are_aggregated(client, db_session):
    for _ in range(2):
        response = client.get("/api/v1/watches/search", params={"q": "SARB-MISSING"})
        assert response.json()["data"] == []
    watch_demand = db_session.scalars(select(MissingWatchDemand)).one()
    assert watch_demand is not None
    assert watch_demand.search_count == 2

    watch_id = client.get(
        "/api/v1/watches/search", params={"q": "SKX007"}
    ).json()["data"][0]["id"]
    response = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "BEZEL", "color": "Purple"},
    )
    assert response.json()["data"] == []
    part_demand = db_session.scalar(
        select(MissingPartDemand).where(
            MissingPartDemand.watch_id == watch_id,
            MissingPartDemand.category == "BEZEL",
        )
    )
    assert part_demand is not None
    assert "Purple" in part_demand.filter_signature


def test_category_aware_filters_and_other_spring_bar(client):
    watch_id = client.get(
        "/api/v1/watches/search", params={"q": "SKX007"}
    ).json()["data"][0]["id"]
    options = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts/filter-options",
        params={"category": "OTHER"},
    )
    assert options.status_code == 200
    assert "SPRING_BAR" in options.json()["data"]["subcategories"]

    parts = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "OTHER", "subcategory": "SPRING_BAR"},
    ).json()["data"]
    assert len(parts) == 1
    assert parts[0]["category"] == "SPRING_BAR"

    straps = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "STRAP", "material": "FKM rubber"},
    ).json()["data"]
    assert len(straps) == 1


def test_broken_offers_are_not_returned(client, db_session):
    offer = db_session.scalars(select(MarketplaceOffer).order_by(MarketplaceOffer.id)).first()
    offer.lifecycle_status = OfferLifecycleStatus.BROKEN
    db_session.commit()
    response = client.get(f"/api/v1/parts/{offer.part_id}/offers")
    assert response.status_code == 200
    assert all(item["id"] != offer.id for item in response.json()["data"])


def test_offer_media_requires_rights_status_and_explicit_display_permission(
    client, db_session
):
    offer = db_session.scalars(select(MarketplaceOffer).order_by(MarketplaceOffer.id)).first()
    offer.lifecycle_status = OfferLifecycleStatus.ACTIVE_URL_ONLY
    media = MarketplaceOfferMedia(
        offer=offer,
        image_url="https://cdn.example.test/product.jpg",
        source_url=offer.product_url,
        source_type=SourceType.SELLER,
        rights_status=RightsStatus.REVIEW_REQUIRED,
        image_status=MediaStatus.REVIEW_REQUIRED,
        display_allowed=False,
        cache_allowed=False,
        is_primary=True,
    )
    db_session.add(media)
    db_session.commit()

    payload = client.get(f"/api/v1/parts/{offer.part_id}/offers").json()["data"]
    row = next(item for item in payload if item["id"] == offer.id)
    assert row["primary_image"] is None

    media.rights_status = RightsStatus.APPROVED_REMOTE
    media.image_status = MediaStatus.ACTIVE
    db_session.commit()
    payload = client.get(f"/api/v1/parts/{offer.part_id}/offers").json()["data"]
    row = next(item for item in payload if item["id"] == offer.id)
    assert row["primary_image"] is None

    media.display_allowed = True
    db_session.commit()
    payload = client.get(f"/api/v1/parts/{offer.part_id}/offers").json()["data"]
    row = next(item for item in payload if item["id"] == offer.id)
    assert row["primary_image"]["image_url"].endswith("product.jpg")
    assert row["primary_image"]["cache_allowed"] is False


def test_production_configuration_rejects_localhost_and_sqlite():
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            public_base_url="http://127.0.0.1:8001",
            database_url="sqlite:///production.db",
            admin_api_key="production-secret",
            admin_password="production-password",
        )
