from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.seed_test_watch_catalog import TEST_WATCHES, seed_test_catalog
from app.models.entities import Watch


def _suggestions(client, query: str):
    response = client.get("/api/v1/watches/autocomplete", params={"q": query})
    assert response.status_code == 200
    return response.json()["data"]


def test_ranked_autocomplete_across_multiple_brands(db_session, client):
    seed_test_catalog(db_session)
    db_session.commit()

    assert [item["model_name"] for item in _suggestions(client, "SK")][:2] == [
        "SKX007",
        "SKX009",
    ]
    assert {item["model_name"] for item in _suggestions(client, "SR")} == {
        "SRPD51",
        "SRPD55",
    }
    assert _suggestions(client, "GA")[0]["model_name"] == "GA-2100-1A1"
    assert _suggestions(client, "126")[0]["reference_number"] == "126610LN"
    assert all(item["brand"] == "Seiko" for item in _suggestions(client, "Sei"))


def test_normalized_exact_search_keeps_canonical_watch(client):
    ids = set()
    for query in (
        "SKX007",
        "skx007",
        "SKX-007",
        "SKX 007",
        "Seiko SKX007",
        "SKX007K1",
    ):
        response = client.get("/api/v1/watches/search", params={"q": query})
        assert response.status_code == 200
        payload = response.json()["data"]
        assert payload[0]["model_name"] == "SKX007"
        ids.add(payload[0]["id"])
    assert len(ids) == 1


def test_conservative_fuzzy_is_suggestion_only(client):
    suggestions = _suggestions(client, "SKX0007")
    assert suggestions[0]["model_name"] == "SKX007"

    # A nearby same-length reference must not be silently substituted.
    assert _suggestions(client, "SKX008") == []
    response = client.get("/api/v1/watches/search", params={"q": "SKX0007"})
    assert response.status_code == 200
    assert response.json()["data"] == []


def test_empty_autocomplete_and_generic_watch_detail(db_session, client):
    seed_test_catalog(db_session)
    db_session.commit()
    assert _suggestions(client, "NO_SUCH_WATCH_999") == []

    casio = _suggestions(client, "GA")[0]
    response = client.get(f'/api/v1/watches/{casio["id"]}')
    assert response.status_code == 200
    detail = response.json()["data"]
    assert detail["brand"]["name"] == "CASIO"
    assert detail["collection"] == "G-SHOCK"
    assert detail["specification"]["movement"]["caliber"] == "Module 5611"
    assert detail["primary_image"] is None
    assert detail["approved_media"] == []


def test_test_catalog_is_idempotent_and_production_filtered(db_session, client):
    seed_test_catalog(db_session)
    seed_test_catalog(db_session)
    db_session.commit()
    count = db_session.scalar(select(func.count(Watch.id)))
    assert count == 4 + len(TEST_WATCHES)

    settings = get_settings()
    previous = settings.app_env
    settings.app_env = "production"
    try:
        assert _suggestions(client, "GA") == []
        watch_id = db_session.scalar(select(Watch.id).where(Watch.model_name == "GA-2100-1A1"))
        assert client.get(f"/api/v1/watches/{watch_id}").status_code == 404
    finally:
        settings.app_env = previous
