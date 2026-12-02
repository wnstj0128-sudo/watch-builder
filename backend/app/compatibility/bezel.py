from app.compatibility.base import CompatibilityEvaluator, numeric_rule


class BezelEvaluator(CompatibilityEvaluator):
    def evaluate(self, watch, part):
        ws, ps = watch.specification, part.specification
        if not ws or not ps:
            return self.finish([])
        return self.finish([
            numeric_rule("outer_diameter", "Outer Diameter", ws.bezel_outer_diameter_mm, ps.outer_diameter_mm, 0.1),
            numeric_rule("inner_diameter", "Inner Diameter", ws.bezel_inner_diameter_mm, ps.inner_diameter_mm, 0.1),
        ])

