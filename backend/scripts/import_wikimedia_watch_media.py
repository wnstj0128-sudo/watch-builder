from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from sqlalchemy import select

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.models.entities import Watch, WatchMedia
from app.models.enums import MediaRole, MediaStatus, RightsStatus, SourceType
from app.services.publication import CatalogPublicationService


API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "WatchBuilderLocalImporter/0.1 (local development; contact: local)"
FREE_LICENSE_HINTS = (
    "CC BY",
    "CC0",
    "PUBLIC DOMAIN",
    "PUBLIC DOMAIN MARK",
)


@dataclass(frozen=True)
class Candidate:
    image_url: str
    thumbnail_url: str | None
    source_url: str
    title: str
    width: int | None
    height: int | None
    license_name: str | None
    license_url: str | None
    artist: str | None
    mime: str | None
    exact_score: int


def _request(params: dict[str, object], retries: int = 2) -> dict:
    query = urlencode({key: value for key, value in params.items() if value is not None})
    request = Request(f"{API_URL}?{query}", headers={"User-Agent": USER_AGENT})
    for attempt in range(retries + 1):
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 429 and attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except URLError:
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    return {}


def _text(value: object) -> str | None:
    if isinstance(value, dict):
        raw = value.get("value")
        return str(raw) if raw else None
    return None


def _score(title: str, brand: str, model: str, reference: str) -> int:
    haystack = "".join(ch for ch in title.upper() if ch.isalnum())
    brand_norm = "".join(ch for ch in brand.upper() if ch.isalnum())
    model_norm = "".join(ch for ch in model.upper() if ch.isalnum())
    ref_norm = "".join(ch for ch in reference.upper() if ch.isalnum())
    score = 0
    if ref_norm and ref_norm in haystack:
        score += 4
    if model_norm and model_norm in haystack:
        score += 3
    if brand_norm and brand_norm in haystack:
        score += 2
    return score


def _is_free_license(candidate: Candidate) -> bool:
    value = f"{candidate.license_name or ''} {candidate.license_url or ''}".upper()
    return any(hint in value for hint in FREE_LICENSE_HINTS)


def search_candidates(watch: Watch, limit: int, min_score: int) -> list[Candidate]:
    results: list[Candidate] = []
    brand = watch.brand.english_name or watch.brand.canonical_name or watch.brand.name
    queries = [
        " ".join(item for item in (brand, watch.model_name, watch.reference_number) if item),
        " ".join(item for item in (brand, watch.model_name) if item),
        watch.model_name,
        watch.reference_number,
    ]
    seen_urls: set[str] = set()
    for query in dict.fromkeys(item for item in queries if item):
        try:
            payload = _request(
                {
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    "gsrnamespace": 6,
                    "gsrsearch": query,
                    "gsrlimit": limit,
                    "prop": "imageinfo",
                    "iiprop": "url|size|dimensions|mime|extmetadata",
                    "iiurlwidth": 640,
                }
            )
        except (HTTPError, URLError) as exc:
            print(f"skip {watch.reference_number} query={query!r}: {exc}")
            continue
        pages = payload.get("query", {}).get("pages", {})
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            metadata = info.get("extmetadata") or {}
            image_url = info.get("url")
            if not image_url or image_url in seen_urls:
                continue
            seen_urls.add(image_url)
            title = page.get("title") or ""
            mime = info.get("mime")
            exact_score = _score(title, brand, watch.model_name, watch.reference_number)
            if mime not in {"image/jpeg", "image/png", "image/webp"}:
                continue
            if exact_score < min_score:
                continue
            results.append(
                Candidate(
                    image_url=image_url,
                    thumbnail_url=info.get("thumburl"),
                    source_url=f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                    title=title,
                    width=info.get("width"),
                    height=info.get("height"),
                    license_name=_text(metadata.get("LicenseShortName")),
                    license_url=_text(metadata.get("LicenseUrl")),
                    artist=_text(metadata.get("Artist")),
                    mime=mime,
                    exact_score=exact_score,
                )
            )
    return sorted(results, key=lambda item: (-item.exact_score, item.title.casefold()))


def import_candidates(
    limit: int,
    max_watches: int | None,
    approve_exact: bool,
    sleep_seconds: float,
    min_score: int,
) -> dict[str, int]:
    stats = {"watches": 0, "created": 0, "updated": 0, "approved": 0, "review_required": 0}
    now = datetime.now(UTC)
    with SessionLocal() as db:
        stmt = (
            select(Watch)
            .join(Watch.brand)
            .order_by(Watch.id)
        )
        if max_watches is not None:
            stmt = stmt.limit(max_watches)
        watches = db.scalars(stmt).all()
        for watch in watches:
            stats["watches"] += 1
            candidates = search_candidates(watch, limit, min_score)
            for index, candidate in enumerate(candidates):
                free_license = _is_free_license(candidate)
                rights_status = (
                    RightsStatus.APPROVED
                    if approve_exact and free_license and candidate.exact_score >= 7
                    else RightsStatus.REVIEW_REQUIRED
                )
                image_status = (
                    MediaStatus.ACTIVE
                    if rights_status == RightsStatus.APPROVED
                    else MediaStatus.REVIEW_REQUIRED
                )
                item = db.scalar(
                    select(WatchMedia).where(
                        WatchMedia.watch_id == watch.id,
                        WatchMedia.image_url == candidate.image_url,
                    )
                )
                if item is None:
                    item = WatchMedia(
                        watch_id=watch.id,
                        image_url=candidate.image_url,
                        thumbnail_url=candidate.thumbnail_url,
                        source_type=SourceType.LICENSED_PROVIDER,
                        source_name="Wikimedia Commons",
                        source_url=candidate.source_url,
                        rights_status=rights_status,
                        image_status=image_status,
                        rights_note=(
                            f"Imported from Wikimedia Commons search. "
                            f"Exactness score={candidate.exact_score}; manual model/reference review recommended."
                        ),
                        attribution_name=candidate.artist,
                        license_name=candidate.license_name,
                        license_url=candidate.license_url,
                        is_primary=index == 0 and candidate.exact_score >= 7,
                        sort_order=index + 10,
                        width=candidate.width,
                        height=candidate.height,
                        media_role=MediaRole.PRIMARY if index == 0 else MediaRole.OTHER,
                        fetched_at=now,
                        verified_at=now if rights_status == RightsStatus.APPROVED else None,
                    )
                    db.add(item)
                    stats["created"] += 1
                else:
                    item.thumbnail_url = candidate.thumbnail_url or item.thumbnail_url
                    item.source_url = candidate.source_url
                    item.rights_status = rights_status
                    item.image_status = image_status
                    item.license_name = candidate.license_name
                    item.license_url = candidate.license_url
                    item.attribution_name = candidate.artist
                    item.width = candidate.width
                    item.height = candidate.height
                    item.fetched_at = now
                    if rights_status == RightsStatus.APPROVED:
                        item.verified_at = now
                    stats["updated"] += 1
                if rights_status == RightsStatus.APPROVED:
                    stats["approved"] += 1
                else:
                    stats["review_required"] += 1
            CatalogPublicationService(db).refresh_watch(watch)
            db.commit()
            if sleep_seconds:
                time.sleep(sleep_seconds)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Import local Wikimedia Commons watch media candidates.")
    parser.add_argument("--limit", type=int, default=5, help="Commons candidates per watch.")
    parser.add_argument("--max-watches", type=int, default=None)
    parser.add_argument("--approve-licensed-exact", action="store_true")
    parser.add_argument("--sleep", type=float, default=0.2)
    parser.add_argument("--min-score", type=int, default=5)
    args = parser.parse_args()
    print(import_candidates(args.limit, args.max_watches, args.approve_licensed_exact, args.sleep, args.min_score))


if __name__ == "__main__":
    main()
