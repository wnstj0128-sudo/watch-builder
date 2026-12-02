from app.compatibility.base import CompatibilityEvaluator, numeric_rule


class CrystalEvaluator(CompatibilityEvaluator):
    def evaluate(self, watch, part):
        ws, ps = watch.specification, part.specification
        if not ws or not ps:
            return self.finish([])
        target = ws.extra_specs.get("crystal_diameter_mm")
        return self.finish([
            numeric_rule("crystal_diameter", "Crystal Diameter", target, ps.outer_diameter_mm, 0.05),
            numeric_rule("crystal_thickness", "Crystal Thickness", ws.extra_specs.get("crystal_thickness_mm"), ps.thickness_mm, 0.05),
        ])

