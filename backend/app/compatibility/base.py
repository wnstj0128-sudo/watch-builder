from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from app.models.entities import Part, Watch
from app.models.enums import CompatibilityStatus, FitType, VerificationMethod


class RuleState(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RuleResult:
    rule: str
    label: str
    status: RuleState
    explanation: str
    expected: str | float | int | None = None
    actual: str | float | int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "label": self.label,
            "status": self.status.value,
            "expected": self.expected,
            "actual": self.actual,
            "explanation": self.explanation,
        }


@dataclass(frozen=True)
class EngineResult:
    status: CompatibilityStatus
    score: int
    method: VerificationMethod = VerificationMethod.RULE_ENGINE
    fit_type: FitType = FitType.UNKNOWN
    rules: list[RuleResult] = field(default_factory=list)
    notes: str | None = None


def numeric_rule(
    rule: str,
    label: str,
    expected: Any,
    actual: Any,
    tolerance: float = 0.01,
) -> RuleResult:
    if expected is None or actual is None:
        return RuleResult(rule, label, RuleState.UNKNOWN, "검증에 필요한 제원 정보가 부족합니다.", expected, actual)
    passed = abs(float(expected) - float(actual)) <= tolerance
    return RuleResult(
        rule,
        label,
        RuleState.PASSED if passed else RuleState.FAILED,
        "제원이 허용 오차 내에서 일치합니다." if passed else "제원이 일치하지 않습니다.",
        float(expected),
        float(actual),
    )


class CompatibilityEvaluator:
    def evaluate(self, watch: Watch, part: Part) -> EngineResult:
        raise NotImplementedError

    def finish(self, rules: list[RuleResult], direct_if_passed: bool = True) -> EngineResult:
        passed = sum(rule.status == RuleState.PASSED for rule in rules)
        failed = sum(rule.status == RuleState.FAILED for rule in rules)
        unknown = sum(rule.status == RuleState.UNKNOWN for rule in rules)
        if failed:
            return EngineResult(CompatibilityStatus.INCOMPATIBLE, max(0, 45 - failed * 15), rules=rules)
        if passed and not unknown:
            score = min(95, 80 + passed * 5)
            return EngineResult(
                CompatibilityStatus.SPEC_MATCH,
                score,
                fit_type=FitType.DIRECT if direct_if_passed else FitType.UNKNOWN,
                rules=rules,
                notes="규칙 기반 제원 일치이며 실제 장착 검증과는 다릅니다.",
            )
        if passed:
            return EngineResult(CompatibilityStatus.LIKELY, min(89, 60 + passed * 8), rules=rules)
        return EngineResult(CompatibilityStatus.UNVERIFIED, 0, rules=rules)

