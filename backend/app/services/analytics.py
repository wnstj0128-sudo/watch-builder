from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.models.entities import AnalyticsEvent
from app.models.enums import AnalyticsEventType


class AnalyticsService(Protocol):
    def track(self, event_type: AnalyticsEventType, **context: Any) -> None: ...


class DatabaseAnalyticsService:
    def __init__(self, db: Session):
        self.db = db

    def track(self, event_type: AnalyticsEventType, **context: Any) -> None:
        allowed = {"anonymous_id", "watch_id", "part_id", "offer_id", "properties"}
        self.db.add(AnalyticsEvent(event_type=event_type, **{k: v for k, v in context.items() if k in allowed}))
        self.db.commit()

