from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_identifier, normalize_part_number
from app.models.entities import ExternalProduct, Part
from app.models.enums import MappingStatus


@dataclass(frozen=True)
class MappingDecision:
    part: Part | None
    status: MappingStatus
    confidence: float
    reason: str


class ExternalProductMappingService:
    """Identifier-first mapping. Titles are candidates only and never verify a part."""

    def __init__(self, db: Session):
        self.db = db

    def map(self, product: ExternalProduct) -> MappingDecision:
        specs = product.raw_specs or {}
        part_number = specs.get("manufacturer_part_number")
        gtin = specs.get("gtin") or specs.get("ean") or specs.get("upc")
        if product.raw_brand and part_number:
            normalized = normalize_part_number(product.raw_brand, str(part_number))
            part = self.db.scalar(select(Part).where(Part.normalized_part_number == normalized))
            if part:
                return MappingDecision(part, MappingStatus.MAPPED, 1.0, "manufacturer_part_number_exact")
        if gtin:
            part = self.db.scalar(select(Part).where(Part.specification.has()))
            # GTIN storage is provider-specific today; retain candidate for review rather than guessing.
            if part and normalize_identifier(str(gtin)) in normalize_identifier(str(part.specification.extra_specs)):
                return MappingDecision(part, MappingStatus.REVIEW_REQUIRED, 0.9, "gtin_candidate")
        return MappingDecision(None, MappingStatus.REVIEW_REQUIRED, 0.0, "no_exact_identifier")
