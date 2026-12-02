from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.models.entities import (
    CompatibilityCandidate,
    Marketplace,
    MarketplaceOffer,
    OfferPriceHistory,
    Part,
    Watch,
)
from app.models.enums import (
    CompatibilityCandidateStatus,
    OfferLifecycleStatus,
)
from app.services.data_budget import DataBudgetExceeded, DataBudgetService


ADMIN_HEADERS = {"X-Admin-Key": "fixture-admin-key"}


def test_data_budget_counts_only_database_media_and_staging(tmp_path):
    database = tmp_path / "catalog.db"
    media = tmp_path / "media"
    staging = tmp_path / "staging"
    media.mkdir()
    staging.mkdir()
    database.write_bytes(b"d" * 100)
    (media / "approved.jpg").write_bytes(b"m" * 200)
    (staging / "batch.json").write_bytes(b"s" * 300)
    service = DataBudgetService()
    service.settings = Settings(
        database_url=f"sqlite:///{database.as_posix()}",
        database_backend="database_url",
        media_cache_dir=str(media),
        raw_staging_dir=str(staging),
        max_data_budget_gb=600 / 1024**3,
    )
    snapshot = service.snapshot()
    assert snapshot.database_bytes == 100
    assert snapshot.media_bytes == 200
    assert snapshot.staging_bytes == 300
    assert snapshot.total_bytes == 600
    with pytest.raises(DataBudgetExceeded):
        service.ensure_capacity(1)


def test_admin_offer_writes_price_history_and_availability(client, db_session):
    part = db_session.scalars(select(Part).order_by(Part.id)).first()
    marketplace = db_session.scalars(select(Marketplace).order_by(Marketplace.id)).first()
    response = client.post(
        "/api/v1/admin/offers",
        headers=ADMIN_HEADERS,
        json={
            "part_id": part.id,
            "marketplace_id": marketplace.id,
            "title": "Reviewed test offer",
            "price": "100.00",
            "currency": "KRW",
            "product_url": "https://example.com/reviewed-test-offer",
            "stock_status": "IN_STOCK",
            "source_type": "ADMIN",
            "is_sample": False,
            "lifecycle_status": "ACTIVE_URL_ONLY",
            "availability_source": "URL_CHECK",
        },
    )
    assert response.status_code == 201
    offer_id = response.json()["data"]["id"]
    history = db_session.scalars(
        select(OfferPriceHistory).where(OfferPriceHistory.offer_id == offer_id)
    ).all()
    assert [(item.price, item.currency) for item in history] == [(Decimal("100.00"), "KRW")]

    payload = {
        "part_id": part.id,
        "marketplace_id": marketplace.id,
        "title": "Reviewed test offer",
        "price": "120.00",
        "currency": "KRW",
        "product_url": "https://example.com/reviewed-test-offer",
        "stock_status": "IN_STOCK",
        "source_type": "ADMIN",
        "is_sample": False,
        "lifecycle_status": "ACTIVE_VERIFIED",
        "availability_source": "MANUAL_REVIEW",
    }
    assert client.put(
        f"/api/v1/admin/offers/{offer_id}", headers=ADMIN_HEADERS, json=payload
    ).status_code == 200
    assert db_session.scalar(
        select(func.count(OfferPriceHistory.id)).where(OfferPriceHistory.offer_id == offer_id)
    ) == 2


def test_offer_visibility_keeps_out_of_stock_but_hides_ended_and_broken(client, db_session):
    offers = db_session.scalars(select(MarketplaceOffer).order_by(MarketplaceOffer.id)).all()
    part_id = offers[0].part_id
    offers[0].lifecycle_status = OfferLifecycleStatus.OUT_OF_STOCK
    offers[1].lifecycle_status = OfferLifecycleStatus.ENDED
    offers[2].lifecycle_status = OfferLifecycleStatus.BROKEN
    db_session.commit()
    visible = client.get(f"/api/v1/parts/{part_id}/offers").json()["data"]
    assert [item["id"] for item in visible] == [offers[0].id]
    assert visible[0]["lifecycle_status"] == "OUT_OF_STOCK"


def test_admin_dashboard_and_compatibility_candidate_review(client, db_session):
    watch = db_session.scalars(select(Watch).order_by(Watch.id)).first()
    part = db_session.scalars(select(Part).order_by(Part.id)).first()
    candidate = CompatibilityCandidate(
        watch_id=watch.id,
        part_id=part.id,
        status=CompatibilityCandidateStatus.REVIEW,
        evidence_snapshot={"source": "test"},
    )
    db_session.add(candidate)
    db_session.commit()
    dashboard = client.get("/api/v1/admin/dashboard", headers=ADMIN_HEADERS)
    assert dashboard.status_code == 200
    assert dashboard.json()["data"]["counts"]["compatibility_pending"] >= 1
    assert "data_budget" in dashboard.json()["data"]
    assert all(
        0 <= value <= 1
        for value in dashboard.json()["data"]["quality"].values()
    )

    reviewed = client.patch(
        f"/api/v1/admin/compatibility-candidates/{candidate.id}/status/REJECTED",
        headers=ADMIN_HEADERS,
        json={"note": "Insufficient official fitment evidence"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["data"]["status"] == "REJECTED"
    assert db_session.get(CompatibilityCandidate, candidate.id).reviewed_at is not None
