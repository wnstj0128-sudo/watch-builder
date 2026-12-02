from sqlalchemy import select

from app.models.entities import Part, PartVariant
from app.models.enums import PartCategory


def test_watch_search_finds_skx007(client):
    response = client.get("/api/v1/watches/search", params={"q": "SKX007"})
    assert response.status_code == 200
    body = response.json()
    assert body["errors"] == []
    assert body["data"][0]["reference_number"] == "SKX007"
    assert body["data"][0]["verification_status"] == "SAMPLE"


def test_part_query_filters_straps(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    response = client.get(f"/api/v1/watches/{watch_id}/compatible-parts", params={"category": "STRAP"})
    assert response.status_code == 200
    items = response.json()["data"]
    assert len(items) == 1
    assert items[0]["category"] == "STRAP"
    assert items[0]["compatibility"]["compatibility_status"] in {"SPEC_MATCH", "LIKELY"}


def test_part_facets_only_return_values_present_in_compatible_results(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    response = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts/facets",
        params={"category": "STRAP"},
    )
    assert response.status_code == 200
    facets = response.json()["data"]
    assert facets["materials"] == [{"value": "FKM rubber", "count": 1}]
    assert facets["lug_widths"] == [{"value": "22", "count": 1}]
    assert facets["end_types"] == [{"value": "STRAIGHT", "count": 1}]
    assert "Leather" not in {item["value"] for item in facets["materials"]}
    assert facets["priced_part_count"] == 1


def test_compatible_parts_supports_repeated_multi_filters_and_offer_filters(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    response = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params=[
            ("category", "STRAP"),
            ("material", "Leather"),
            ("material", "FKM rubber"),
            ("lug_width", "22"),
            ("currency", "KRW"),
            ("availability", "UNKNOWN"),
            ("has_price", "true"),
            ("sort", "PRICE_LOW"),
        ],
    )
    assert response.status_code == 200
    assert response.json()["meta"]["total"] == 1

    empty = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "STRAP", "color": "Black"},
    )
    assert empty.status_code == 200
    assert empty.json()["data"] == []


def test_other_category_facets_and_subcategory_filter_include_spring_bars(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    facets = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts/facets",
        params={"category": "OTHER"},
    ).json()["data"]
    assert {item["value"] for item in facets["subcategories"]} == {"SPRING_BAR"}
    response = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "OTHER", "subcategory": "SPRING_BAR"},
    )
    assert response.status_code == 200
    assert response.json()["data"][0]["category"] == "SPRING_BAR"


def test_part_variants_drive_color_facets_and_server_filter(client, db_session):
    strap = db_session.scalar(select(Part).where(Part.category == PartCategory.STRAP))
    db_session.add_all([
        PartVariant(part=strap, name="Black option", color="Black", material="FKM rubber"),
        PartVariant(part=strap, name="Navy option", color="Navy Blue", material="FKM rubber"),
    ])
    db_session.commit()
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    facets = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts/facets",
        params={"category": "STRAP"},
    ).json()["data"]
    assert {item["value"] for item in facets["colors"]} == {"Black", "Navy Blue"}
    response = client.get(
        f"/api/v1/watches/{watch_id}/compatible-parts",
        params={"category": "STRAP", "color": "Navy Blue"},
    )
    assert response.status_code == 200
    assert response.json()["meta"]["total"] == 1


def test_compatible_parts_excludes_unverified_and_incompatible(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    response = client.get(f"/api/v1/watches/{watch_id}/compatible-parts")
    assert response.status_code == 200
    statuses = {item["compatibility"]["compatibility_status"] for item in response.json()["data"]}
    assert statuses <= {"VERIFIED", "SPEC_MATCH", "LIKELY"}

    crystal = client.get(f"/api/v1/watches/{watch_id}/compatible-parts", params={"category": "CRYSTAL"})
    assert crystal.status_code == 200
    assert crystal.json()["data"] == []

    detail = client.get(f"/api/v1/watches/{watch_id}").json()["data"]
    assert detail["compatible_part_counts"].get("CRYSTAL", 0) == 0


def test_offer_query_is_explicitly_sample(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    part = client.get(f"/api/v1/watches/{watch_id}/compatible-parts", params={"category": "STRAP"}).json()["data"][0]
    response = client.get(f"/api/v1/parts/{part['id']}/offers")
    assert response.status_code == 200
    offers = response.json()["data"]
    assert len(offers) == 3
    assert all(offer["is_sample"] for offer in offers)
    assert all("/r/" in offer["redirect_url"] for offer in offers)


def test_offer_redirect_records_then_redirects(client):
    watch_id = client.get("/api/v1/watches/search", params={"q": "SKX007"}).json()["data"][0]["id"]
    part = client.get(f"/api/v1/watches/{watch_id}/compatible-parts", params={"category": "STRAP"}).json()["data"][0]
    offer = client.get(f"/api/v1/parts/{part['id']}/offers").json()["data"][0]
    response = client.get(f"/r/{offer['id']}", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"].startswith("https://example.com/")


def test_not_found_uses_error_envelope(client):
    response = client.get("/api/v1/watches/999999")
    assert response.status_code == 404
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["code"] == "HTTP_404"
