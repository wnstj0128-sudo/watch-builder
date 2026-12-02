import json
import re
import unicodedata
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_identifier
from app.models.entities import MissingPartDemand, MissingWatchDemand


def sanitized_catalog_query(value: str) -> str | None:
    value = unicodedata.normalize("NFKC", value).strip()[:80]
    value = "".join(character for character in value if unicodedata.category(character)[0] != "C")
    if not value or "@" in value or "://" in value or re.search(r"\b\d{3}[- ]\d{3,4}[- ]\d{4}\b", value):
        return None
    return value


class DemandTrackingService:
    def __init__(self, db: Session):
        self.db = db

    def missing_watch(self, query: str) -> None:
        display = sanitized_catalog_query(query)
        if not display:
            return
        normalized = normalize_identifier(display)[:100]
        if not normalized:
            return
        item = self.db.scalar(
            select(MissingWatchDemand).where(MissingWatchDemand.normalized_query == normalized)
        )
        if item is None:
            item = MissingWatchDemand(normalized_query=normalized, display_query=display, search_count=1)
            self.db.add(item)
        else:
            item.search_count += 1
            item.display_query = display
            item.last_seen_at = datetime.now(UTC)
        self.db.commit()

    def missing_part(self, watch_id: int, category: str, filters: dict[str, object]) -> None:
        compact = {key: value for key, value in sorted(filters.items()) if value}
        signature = json.dumps(compact, ensure_ascii=True, separators=(",", ":"), default=str)[:300]
        item = self.db.scalar(select(MissingPartDemand).where(
            MissingPartDemand.watch_id == watch_id,
            MissingPartDemand.category == category[:40],
            MissingPartDemand.filter_signature == signature,
        ))
        if item is None:
            item = MissingPartDemand(
                watch_id=watch_id,
                category=category[:40],
                filter_signature=signature,
                view_count=1,
            )
            self.db.add(item)
        else:
            item.view_count += 1
            item.last_seen_at = datetime.now(UTC)
        self.db.commit()
