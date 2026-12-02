"""Exercise the MVP backend flow against the configured local database."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base  # noqa: E402
import app.models.entities  # noqa: E402,F401
from app.main import app  # noqa: E402


def main() -> None:
    client = TestClient(app)
    search = client.get("/api/v1/watches/search", params={"q": "SKX007"})
    watch = search.json()["data"][0]
    detail = client.get(f"/api/v1/watches/{watch['id']}")
    parts = client.get(
        f"/api/v1/watches/{watch['id']}/compatible-parts", params={"category": "STRAP"}
    )
    part = parts.json()["data"][0]
    part_detail = client.get(f"/api/v1/parts/{part['id']}")
    compatibility = client.get(f"/api/v1/parts/{part['id']}/compatibility/{watch['id']}")
    offers = client.get(f"/api/v1/parts/{part['id']}/offers")
    offer = offers.json()["data"][0]
    redirect = client.get(f"/r/{offer['id']}", follow_redirects=False)
    statuses = [
        search.status_code,
        detail.status_code,
        parts.status_code,
        part_detail.status_code,
        compatibility.status_code,
        offers.status_code,
        redirect.status_code,
    ]
    expected = [200, 200, 200, 200, 200, 200, 307]
    if statuses != expected:
        raise SystemExit(f"Unexpected response sequence: {statuses}")
    print("SCENARIO_STATUS", statuses)
    print(
        "SCENARIO",
        watch["reference_number"],
        part["category"],
        compatibility.json()["data"]["compatibility_status"],
        len(offers.json()["data"]),
        redirect.headers["location"],
    )
    print("TABLES", ", ".join(sorted(Base.metadata.tables)))
    print(
        "ROUTES",
        ", ".join(sorted(route.path for route in app.routes if hasattr(route, "path"))),
    )


if __name__ == "__main__":
    main()
