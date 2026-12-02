from datetime import datetime, timezone

from app.compatibility.base import EngineResult
from app.models.entities import Compatibility
from app.models.enums import CompatibilityStatus, VerificationMethod


EVIDENCE_METHODS = {VerificationMethod.MANUFACTURER, VerificationMethod.MANUAL_REVIEW}


def validate_verified_claim(
    status: CompatibilityStatus,
    method: VerificationMethod,
    evidence_source: str | None,
    verified_at: datetime | None,
) -> None:
    if status != CompatibilityStatus.VERIFIED:
        return
    if method not in EVIDENCE_METHODS:
        raise ValueError("VERIFIED requires MANUFACTURER or MANUAL_REVIEW evidence")
    if not evidence_source or not verified_at:
        raise ValueError("VERIFIED requires an evidence source and verification timestamp")


def compatibility_from_engine(watch_id: int, part_id: int, result: EngineResult) -> Compatibility:
    if result.status == CompatibilityStatus.VERIFIED:
        raise ValueError("Rule engine cannot issue VERIFIED status")
    return Compatibility(
        watch_id=watch_id,
        part_id=part_id,
        compatibility_status=result.status,
        compatibility_score=result.score,
        verification_method=result.method,
        fit_type=result.fit_type,
        notes=result.notes,
        rule_results=[rule.as_dict() for rule in result.rules],
    )


def manually_verified_compatibility(
    watch_id: int,
    part_id: int,
    score: int,
    evidence_source: str,
    notes: str,
) -> Compatibility:
    verified_at = datetime.now(timezone.utc)
    validate_verified_claim(
        CompatibilityStatus.VERIFIED,
        VerificationMethod.MANUAL_REVIEW,
        evidence_source,
        verified_at,
    )
    return Compatibility(
        watch_id=watch_id,
        part_id=part_id,
        compatibility_status=CompatibilityStatus.VERIFIED,
        compatibility_score=score,
        verification_method=VerificationMethod.MANUAL_REVIEW,
        evidence_source=evidence_source,
        verified_at=verified_at,
        notes=notes,
        rule_results=[],
    )

