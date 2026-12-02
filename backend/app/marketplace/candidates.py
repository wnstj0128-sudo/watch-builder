"""Conservative title extraction and watch-specific evaluation, never auto-verification."""
import re
from dataclasses import asdict, dataclass
from types import SimpleNamespace

from app.compatibility.registry import evaluate_compatibility
from app.models.entities import PartSpecification
from app.models.enums import CompatibilityStatus, PartCategory


def normalized(value):
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def watch_references(watch):
    values = [watch.reference_number, watch.model_name, *(alias.alias for alias in watch.aliases)]
    refs = []
    for value in values:
        # Retain explicit reference tokens (including segmented Casio/Tissot references).
        refs.extend(re.findall(r"(?<![A-Z0-9])[A-Z]{1,8}[-. ]?\d{2,}(?:[A-Z0-9.-]*[A-Z0-9])?", value.upper()))
    if watch.reference_number:
        refs.insert(0, watch.reference_number)
    return list(dict.fromkeys(normalized(ref) for ref in refs if len(normalized(ref)) >= 4))


def generate_queries(watch, part_type):
    refs = sorted(watch_references(watch), key=lambda r: (len(r), r)) or [watch.reference_number]
    ref = refs[0]
    brand = watch.brand.name
    width = getattr(watch.specification, "lug_width_mm", None)
    size = f"{float(width):g}mm" if width is not None else ""
    terms = {"STRAP": "strap", "BRACELET": "bracelet", "BEZEL": "bezel", "BEZEL_INSERT": "bezel insert",
             "CRYSTAL": "crystal", "SPRING_BAR": "spring bars", "CASEBACK": "case back", "CROWN": "crown",
             "OTHER": "watch replacement parts"}
    term = terms[part_type]
    queries = [f"{brand} {ref} {term}", f"{ref} {term}"]
    if part_type in {"STRAP", "BRACELET", "SPRING_BAR"} and size:
        queries.insert(1, f"{ref} {term} {size}")
        if part_type == "STRAP":
            queries.insert(0, f"{size} watch strap")
    if part_type == "BEZEL":
        queries.insert(1, f"{ref} replacement bezel")
        queries.append(f"{ref} coin edge bezel")
    if part_type == "CRYSTAL":
        queries.insert(1, f"{ref} sapphire crystal")
        queries.append(f"{ref} replacement crystal")
    if part_type == "STRAP":
        queries.append(f"{ref} rubber strap")
    queries.extend(f"{r} {term}" for r in refs)
    queries.append(f"{brand} {watch.model_name} {term}")
    if watch.family:
        queries.append(f"{brand} {watch.family.name} {term}")
    return list(dict.fromkeys(" ".join(q.split())[:150] for q in queries))


@dataclass
class ParsedTitle:
    part_type: str | None
    references: list[str]
    brand: str | None
    lug_width_mm: float | None
    diameter_mm: float | None
    thickness_mm: float | None
    material: str | None
    color: str | None
    shape: str | None
    attachment_type: str | None
    end_type: str | None


def parse_title(title):
    text = title.lower()
    category = None
    patterns = [("BEZEL_INSERT", r"bezel\s+insert"), ("SPRING_BAR", r"spring\s*bars?"),
                ("CASEBACK", r"case\s*back"), ("CROWN", r"\bcrown\b"),
                ("BRACELET", r"bracelet|jubilee|oyster|metal\s+(?:band|strap)|steel\s+(?:band|strap)"),
                ("STRAP", r"\bstrap\b|\bwatch\s*band\b"), ("BEZEL", r"\bbezel\b"),
                ("CRYSTAL", r"\bcrystal\b|sapphire\s+glass")]
    for value, pattern in patterns:
        if re.search(pattern, text):
            category = value
            break
    if category == "SPRING_BAR" and re.search(r"\bbracelet\b|\bstrap\b", text):
        category = "BRACELET" if "bracelet" in text else "STRAP"
    # A tool for removing a bezel is not a bezel.
    if re.search(r"\b(remover|removal tool|press tool|repair kit)\b", text):
        category = "OTHER"
    if re.search(r"\b(?:automatic|quartz|mechanical)\b.*\bwatch\b", text) and not re.search(r"\b(?:for|replacement)\b", text):
        category = None
    sizes = set(float(x) for x in re.findall(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*mm\b", text))
    width = next(iter(sizes)) if len(sizes) == 1 and category in {"STRAP", "BRACELET"} else None
    def explicit(pattern):
        found = re.search(pattern, text)
        return float(found.group(1)) if found else None
    diameter = explicit(r"(?:diameter|dia\.?|[øØ])\s*[:=]?\s*(\d+(?:\.\d+)?)\s*mm")
    if diameter is None:
        diameter = explicit(r"(\d+(?:\.\d+)?)\s*mm\s*(?:diameter|dia\b)")
    thickness = explicit(r"(\d+(?:\.\d+)?)\s*mm\s*thick")
    refs = [normalized(x) for x in re.findall(r"(?<![A-Z0-9])[A-Z]{1,8}[-. ]?\d{2,}(?:[A-Z0-9.-]*[A-Z0-9])?", title.upper())]
    brand = next((x for x in ("seiko", "casio", "citizen", "orient", "tissot", "rolex", "omega", "tudor") if re.search(r"\b" + x + r"\b", text)), None)
    material = next((x for x in ("stainless steel", "titanium", "sapphire", "ceramic", "rubber", "silicone", "leather", "nylon") if x in text), None)
    color = next((x for x in ("black", "blue", "silver", "gold", "green", "white", "red", "brown") if re.search(r"\b" + x + r"\b", text)), None)
    shape = next((x.upper() for x in ("double domed", "domed", "flat") if x in text), None)
    end_type = "STRAIGHT" if "straight end" in text else "CURVED" if "curved end" in text else None
    attachment = "QUICK_RELEASE" if "quick release" in text else "SPRING_BAR" if "spring bar" in text else None
    if "integrated" in text or "proprietary" in text:
        attachment = "INTEGRATED"
    return ParsedTitle(category, list(dict.fromkeys(refs)), brand, width, diameter, thickness, material, color, shape, attachment, end_type)


def score_candidate(watch, title, part_type):
    parsed = parse_title(title)
    reasons = []
    result = {"compatibility_status": "UNKNOWN", "compatibility_score": 0.1,
              "extracted": asdict(parsed), "reasons": reasons, "rules": []}
    def decide(status, score, reason):
        result.update(compatibility_status=status, compatibility_score=score)
        reasons.append(reason)
        return result
    if parsed.part_type is None:
        return decide("UNKNOWN", 0, "PART_TYPE_NOT_IDENTIFIED")
    if parsed.part_type != part_type and not (part_type == "OTHER" and parsed.part_type in {"OTHER", "SPRING_BAR", "CASEBACK", "CROWN", "BEZEL_INSERT"}):
        return decide("INCOMPATIBLE", 0, "PART_TYPE_MISMATCH")
    matched = set(watch_references(watch)) & set(parsed.references)
    for ref in matched:
        if re.search(r"(?:not\s+(?:fit|for|compatible\s+with)|except|excluding)\s+(?:seiko\s+)?" + re.escape(ref) + r"\b", title, re.I):
            return decide("INCOMPATIBLE", 0, "EXPLICIT_EXCLUSION")
    spec = PartSpecification(width_mm=parsed.lug_width_mm, outer_diameter_mm=parsed.diameter_mm,
        thickness_mm=parsed.thickness_mm, material=parsed.material, color=parsed.color,
        shape=parsed.shape, end_type=parsed.end_type, extra_specs={})
    engine = evaluate_compatibility(watch, SimpleNamespace(category=PartCategory(parsed.part_type), specification=spec))
    result["rules"] = [rule.as_dict() for rule in engine.rules]
    required = {
        "STRAP": ["attachment_type"],
        "BRACELET": ["case_family", "endlink_geometry", "springbar_position"],
        "BEZEL": ["case_family", "mounting_method"],
        "CRYSTAL": ["crystal_shape", "gasket"],
    }.get(parsed.part_type, [])
    for field in required:
        result["rules"].append({"rule": field, "label": field, "status": "unknown",
            "expected": None, "actual": None, "explanation": "Additional fitment evidence is required."})
    if engine.status == CompatibilityStatus.INCOMPATIBLE:
        return decide("INCOMPATIBLE", 0, "SPECIFICATION_CONFLICT")
    if part_type == "CRYSTAL" and watch.specification:
        expected_shape = (watch.specification.extra_specs or {}).get("crystal_shape")
        if expected_shape and parsed.shape and str(expected_shape).upper() != parsed.shape:
            return decide("INCOMPATIBLE", 0, "CRYSTAL_SHAPE_CONFLICT")
    if matched:
        reasons.append("SELLER_REFERENCE_MATCH")
        # Seller's title is a claim, not physical/manufacturer verification.
        return decide("PROBABLE", 0.85, "FITMENT_REVIEW_REQUIRED")
    if parsed.references and part_type != "STRAP":
        return decide("UNKNOWN", 0.15, "OTHER_REFERENCE_OR_VARIANT")
    if part_type == "STRAP" and parsed.lug_width_mm is not None and getattr(watch.specification, "lug_width_mm", None) is not None:
        if parsed.attachment_type == "INTEGRATED":
            return decide("UNKNOWN", 0.2, "PROPRIETARY_ATTACHMENT_REQUIRES_REFERENCE")
        return decide("PROBABLE", 0.65, "WIDTH_MATCH_ATTACHMENT_UNCONFIRMED")
    guards = {"BRACELET": "CASE_FAMILY_ENDLINK_SPRINGBAR_POSITION_REQUIRED",
              "BEZEL": "CASE_FAMILY_MOUNTING_DIMENSIONS_REQUIRED",
              "CRYSTAL": "DIAMETER_THICKNESS_SHAPE_GASKET_REQUIRED"}
    return decide("UNKNOWN", 0.3 if engine.score else 0.1, guards.get(part_type, "INSUFFICIENT_FITMENT_EVIDENCE"))
