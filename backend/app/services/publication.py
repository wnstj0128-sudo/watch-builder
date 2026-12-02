from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    Compatibility,
    CompatibilityEvidence,
    MarketplaceOffer,
    MarketplaceOfferMedia,
    Part,
    Watch,
)
from app.models.enums import (
    COMPATIBLE_STATUSES,
    IngestionStatus,
    MediaStatus,
    OfferLifecycleStatus,
    RightsStatus,
    SourceVerificationStatus,
    VerificationStatus,
    WatchPublicationStatus,
)


APPROVED_RIGHTS = (RightsStatus.APPROVED, RightsStatus.APPROVED_REMOTE)
ACTUAL_VERIFICATION = (
    VerificationStatus.VERIFIED,
    VerificationStatus.OFFICIAL_VERIFIED,
    VerificationStatus.TRUSTED_VERIFIED,
    VerificationStatus.REVIEWED,
)


@dataclass(frozen=True)
class PublicationDecision:
    publishable: bool
    status: WatchPublicationStatus
    reasons: tuple[str, ...]


class CatalogPublicationService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _core_spec_count(watch: Watch) -> int:
        spec = watch.specification
        if spec is None:
            return 0
        values = (
            spec.case_diameter_mm,
            spec.case_thickness_mm,
            spec.lug_width_mm,
            spec.lug_to_lug_mm,
            spec.crystal_type,
            spec.case_material,
            spec.water_resistance_m,
            spec.movement_id,
        )
        return sum(value is not None for value in values)

    def evaluate_watch(self, watch: Watch) -> PublicationDecision:
        reasons: list[str] = []
        if watch.verification_status not in ACTUAL_VERIFICATION:
            reasons.append("actual_verification_required")
        if not watch.normalized_reference or not watch.reference_number:
            reasons.append("canonical_reference_required")
        if self._core_spec_count(watch) < 4:
            reasons.append("core_specification_incomplete")
        source_ok = any(
            source.ingestion_status == IngestionStatus.VERIFIED
            and source.verification_status in (
                SourceVerificationStatus.VERIFIED,
                SourceVerificationStatus.OFFICIAL_SOURCE,
                SourceVerificationStatus.TRUSTED_SOURCE,
                SourceVerificationStatus.MANUAL_REVIEW,
            )
            for source in watch.data_sources
        )
        if not source_ok:
            reasons.append("verified_source_required")
        if not reasons:
            return PublicationDecision(True, WatchPublicationStatus.PUBLISHABLE, ())
        if "core_specification_incomplete" in reasons:
            status = WatchPublicationStatus.DATA_PARTIAL
        else:
            status = WatchPublicationStatus.REVIEW_REQUIRED
        return PublicationDecision(False, status, tuple(reasons))

    def refresh_watch(self, watch: Watch) -> PublicationDecision:
        decision = self.evaluate_watch(watch)
        watch.publication_status = decision.status
        watch.publishable_at = datetime.now(UTC) if decision.publishable else None
        return decision

    def refresh_all_watches(self) -> dict[str, int]:
        counts = {status.value: 0 for status in WatchPublicationStatus}
        for watch in self.db.scalars(select(Watch)).unique().all():
            decision = self.refresh_watch(watch)
            counts[decision.status.value] += 1
        self.db.commit()
        return counts

    def part_has_approved_image(self, part: Part) -> bool:
        if any(
            media.rights_status in APPROVED_RIGHTS
            and media.image_status == MediaStatus.ACTIVE
            for media in part.media
        ):
            return True
        return bool(self.db.scalar(
            select(MarketplaceOfferMedia.id)
            .join(MarketplaceOffer, MarketplaceOffer.id == MarketplaceOfferMedia.offer_id)
            .where(
                MarketplaceOffer.part_id == part.id,
                MarketplaceOfferMedia.rights_status.in_(APPROVED_RIGHTS),
                MarketplaceOfferMedia.image_status == MediaStatus.ACTIVE,
            )
            .limit(1)
        ))

    def part_is_publishable(self, part: Part) -> bool:
        if part.verification_status not in ACTUAL_VERIFICATION:
            return False
        if not part.source_url or not (part.official_product_url or part.offers):
            return False
        # Product imagery belongs to marketplace listings; a Part needs no image.
        compatibility_ids = select(Compatibility.id).where(
            Compatibility.part_id == part.id,
            Compatibility.compatibility_status.in_(COMPATIBLE_STATUSES),
        )
        return bool(self.db.scalar(
            select(CompatibilityEvidence.id)
            .where(CompatibilityEvidence.compatibility_id.in_(compatibility_ids))
            .limit(1)
        ))

    @staticmethod
    def offer_is_visible(offer: MarketplaceOffer) -> bool:
        return (
            not offer.is_sample
            and offer.lifecycle_status
            not in (OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN)
        )
