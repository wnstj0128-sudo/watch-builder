from app.compatibility.base import CompatibilityEvaluator, numeric_rule


class SpringBarEvaluator(CompatibilityEvaluator):
    def evaluate(self, watch, part):
        ws, ps = watch.specification, part.specification
        if not ws or not ps:
            return self.finish([])
        return self.finish([
            numeric_rule("lug_width", "Lug Width", ws.lug_width_mm, ps.width_mm),
            numeric_rule("spring_bar_diameter", "Diameter", ws.spring_bar_diameter_mm, ps.spring_bar_diameter_mm, 0.1),
        ])

