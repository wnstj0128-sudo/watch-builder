from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import MarketplaceOffer
from app.models.enums import OfferLifecycleStatus


class OfferRefreshService:
    def __init__(self, db: Session):
        self.db = db

    def stale_offers(self) -> list[MarketplaceOffer]:
        cutoff = datetime.now(UTC) - timedelta(hours=get_settings().offer_stale_hours)
        return list(self.db.scalars(select(MarketplaceOffer).where(
            (MarketplaceOffer.last_checked_at.is_(None)) | (MarketplaceOffer.last_checked_at < cutoff),
            MarketplaceOffer.lifecycle_status.notin_((OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)),
        )).all())

    def mark_broken(self, offer: MarketplaceOffer) -> None:
        offer.lifecycle_status = OfferLifecycleStatus.BROKEN
        offer.last_checked_at = datetime.now(UTC)
        self.db.commit()
