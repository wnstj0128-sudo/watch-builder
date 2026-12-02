from app.compatibility.base import CompatibilityEvaluator
from app.compatibility.bezel import BezelEvaluator
from app.compatibility.bezel_insert import BezelInsertEvaluator
from app.compatibility.bracelet import BraceletEvaluator
from app.compatibility.crystal import CrystalEvaluator
from app.compatibility.spring_bar import SpringBarEvaluator
from app.compatibility.strap import StrapEvaluator
from app.models.entities import Part, Watch
from app.models.enums import PartCategory


_EVALUATORS: dict[PartCategory, CompatibilityEvaluator] = {
    PartCategory.STRAP: StrapEvaluator(),
    PartCategory.BRACELET: BraceletEvaluator(),
    PartCategory.SPRING_BAR: SpringBarEvaluator(),
    PartCategory.BEZEL: BezelEvaluator(),
    PartCategory.BEZEL_INSERT: BezelInsertEvaluator(),
    PartCategory.CRYSTAL: CrystalEvaluator(),
}


class GenericEvaluator(CompatibilityEvaluator):
    def evaluate(self, watch: Watch, part: Part):
        return self.finish([])


_GENERIC_EVALUATOR = GenericEvaluator()


def evaluate_compatibility(watch: Watch, part: Part):
    evaluator = _EVALUATORS.get(part.category, _GENERIC_EVALUATOR)
    return evaluator.evaluate(watch, part)
