from decimal import Decimal

import pytest

from app.compatibility import evaluate_compatibility
from app.compatibility.domain import validate_verified_claim
from app.models.entities import Part, PartSpecification, Watch, WatchSpecification
from app.models.enums import CompatibilityStatus, PartCategory, VerificationMethod


def test_matching_strap_is_spec_match_not_verified():
    watch = Watch(model_name="Fixture", reference_number="W", slug="w", brand_id=1)
    watch.specification = WatchSpecification(lug_width_mm=Decimal("22"), spring_bar_diameter_mm=Decimal("2.5"))
    part = Part(name="Fixture Strap", category=PartCategory.STRAP)
    part.specification = PartSpecification(
        width_mm=Decimal("22"), spring_bar_diameter_mm=Decimal("2.5"), end_type="STRAIGHT",
        extra_specs={"case_clearance_verified": True},
    )
    result = evaluate_compatibility(watch, part)
    assert result.status == CompatibilityStatus.SPEC_MATCH
    assert result.score < 100
    assert all(rule.status.value == "passed" for rule in result.rules)


def test_rule_engine_cannot_claim_verified_without_evidence():
    with pytest.raises(ValueError):
        validate_verified_claim(
            CompatibilityStatus.VERIFIED,
            VerificationMethod.RULE_ENGINE,
            evidence_source=None,
            verified_at=None,
        )


def test_mismatched_lug_width_is_incompatible():
    watch = Watch(model_name="Fixture", reference_number="W", slug="w", brand_id=1)
    watch.specification = WatchSpecification(lug_width_mm=Decimal("22"))
    part = Part(name="20mm Strap", category=PartCategory.STRAP)
    part.specification = PartSpecification(width_mm=Decimal("20"), end_type="STRAIGHT")
    result = evaluate_compatibility(watch, part)
    assert result.status == CompatibilityStatus.INCOMPATIBLE
