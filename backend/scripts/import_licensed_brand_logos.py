"""Import a curated set of copyright-cleared brand logos from Commons.

Only exact file titles with explicit Public Domain/CC0/CC BY metadata are
accepted. The source file page and attribution are retained. Trademark rights
remain separate from copyright and the logos are used only to identify the
related catalog brand.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqlalchemy import select

from app.db.session import SessionLocal
from app.importers.normalization import normalize_identifier
from app.models.entities import Brand, BrandMedia
from app.models.enums import MediaStatus, RightsStatus, SourceType


API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "WatchBuilderCatalog/1.0 (+licensed logo metadata import)"
FILES = {
    "Seiko": "File:Seiko logo.svg",
    "Grand Seiko": "File:Grand Seiko Logo.svg",
    "Tissot": "File:Tissot Logo (2023).png",
    "Casio": "File:Casio logo.svg",
    "Citizen": "File:Citizen logo.svg",
}
ALLOWED_LICENSES = {"Public domain", "CC0", "CC BY 4.0", "CC BY-SA 4.0"}


def _metadata(title: str) -> dict | None:
    params = urlencode({
        "action": "query",
        "format": "json",
        "titles": title,
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": 640,
    })
    request = Request(f"{API_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=25) as response:
        payload = json.load(response)
    page = next(iter(payload.get("query", {}).get("pages", {}).values()), {})
    info = (page.get("imageinfo") or [{}])[0]
    if page.get("missing") is not None or not info:
        return None
    metadata = info.get("extmetadata") or {}
    value = lambda key: (metadata.get(key) or {}).get("value")
    return {
        "logo_url": info.get("thumburl") or info.get("url"),
        "source_url": f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
        "license_name": value("LicenseShortName"),
        "license_url": value("LicenseUrl"),
        "attribution_name": value("Artist"),
    }


def main() -> None:
    db = SessionLocal()
    stats = {"created": 0, "updated": 0, "skipped": 0}
    try:
        now = datetime.now(UTC)
        for canonical_name, title in FILES.items():
            brand = db.scalar(select(Brand).where(
                Brand.normalized_name == normalize_identifier(canonical_name)
            ))
            data = _metadata(title)
            if brand is None or data is None or data["license_name"] not in ALLOWED_LICENSES:
                stats["skipped"] += 1
                continue
            item = db.scalar(select(BrandMedia).where(
                BrandMedia.brand_id == brand.id,
                BrandMedia.logo_url == data["logo_url"],
            ))
            if item is None:
                item = BrandMedia(brand=brand, logo_url=data["logo_url"])
                db.add(item)
                stats["created"] += 1
            else:
                stats["updated"] += 1
            item.source_url = data["source_url"]
            item.source_name = "Wikimedia Commons"
            item.source_type = SourceType.LICENSED_PROVIDER
            item.rights_status = RightsStatus.APPROVED
            item.image_status = MediaStatus.ACTIVE
            item.rights_note = (
                "Exact curated brand logo with copyright license metadata; "
                "used only for catalog brand identification. Trademark rights remain separate."
            )
            item.attribution_name = data["attribution_name"]
            item.license_name = data["license_name"]
            item.license_url = data["license_url"]
            item.is_primary = True
            item.updated_at = now
            db.commit()
        print(json.dumps(stats, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
