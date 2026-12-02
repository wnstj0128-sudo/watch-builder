from app.compatibility.base import CompatibilityEvaluator, RuleResult, RuleState, numeric_rule
from app.models.entities import Part, Watch


class StrapEvaluator(CompatibilityEvaluator):
    def evaluate(self, watch: Watch, part: Part):
        watch_spec = watch.specification
        part_spec = part.specification
        if not watch_spec or not part_spec:
            return self.finish([])
        rules = [
            numeric_rule("lug_width", "Lug Width", watch_spec.lug_width_mm, part_spec.width_mm),
            numeric_rule(
                "spring_bar_diameter",
                "Spring Bar Diameter",
                watch_spec.spring_bar_diameter_mm,
                part_spec.spring_bar_diameter_mm,
                tolerance=0.1,
            ),
        ]
        end_type = (part_spec.end_type or "").upper()
        rules.append(
            RuleResult(
                "end_type",
                "End Type",
                RuleState.PASSED if end_type in {"STRAIGHT", "UNIVERSAL"} else RuleState.UNKNOWN,
                "직선형/범용 엔드입니다." if end_type in {"STRAIGHT", "UNIVERSAL"} else "케이스 엔드 형상 확인이 필요합니다.",
                "STRAIGHT or UNIVERSAL",
                part_spec.end_type,
            )
        )
        clearance = (part_spec.extra_specs or {}).get("case_clearance_verified")
        rules.append(
            RuleResult(
                "case_clearance",
                "Case Clearance",
                RuleState.PASSED if clearance is True else RuleState.FAILED if clearance is False else RuleState.UNKNOWN,
                "케이스 간섭 검증 정보입니다." if clearance is not None else "실물 케이스 간섭 정보가 없습니다.",
                True,
                clearance,
            )
        )
        return self.finish(rules)
