from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_part_number
from app.models.entities import Brand, Part, PartSpecification
from app.models.enums import (
    PartCategory,
    PartFitScope,
    PartSubcategory,
    SourceType,
    VerificationStatus,
)


@dataclass(frozen=True)
class PartImportRecord:
    manufacturer: str
    name: str
    manufacturer_part_number: str | None
    category: PartCategory
    official_product_url: str
    source_type: SourceType
    source_url: str
    description: str | None = None
    specifications: dict = field(default_factory=dict)
    subcategory: PartSubcategory | None = None
    fit_scope: PartFitScope = PartFitScope.MODEL_SPECIFIC
    verified: bool = False


class PartImporter:
    def __init__(self, db: Session):
        self.db = db

    def import_record(self, record: PartImportRecord) -> Part:
        normalized = (
            normalize_part_number(record.manufacturer, record.manufacturer_part_number)
            if record.manufacturer_part_number
            else None
        )
        part = self.db.scalar(
            select(Part).where(Part.normalized_part_number == normalized)
        ) if normalized else self.db.scalar(
            select(Part).where(
                Part.manufacturer == record.manufacturer,
                Part.name == record.name,
                Part.official_product_url == record.official_product_url,
            )
        )
        if part is None:
            brand = self.db.scalar(select(Brand).where(Brand.name.ilike(record.manufacturer)))
            if brand is None:
                brand = Brand(name=record.manufacturer, slug=record.manufacturer.lower().replace(" ", "-"))
                self.db.add(brand)
                self.db.flush()
            part = Part(
                brand=brand, manufacturer=record.manufacturer, name=record.name,
                part_number=record.manufacturer_part_number,
                manufacturer_part_number=record.manufacturer_part_number,
                normalized_part_number=normalized, category=record.category,
                subcategory=record.subcategory, fit_scope=record.fit_scope,
                official_product_url=record.official_product_url, source_type=record.source_type,
                source_url=record.source_url, description=record.description,
                verification_status=VerificationStatus.VERIFIED if record.verified else VerificationStatus.UNVERIFIED,
            )
            self.db.add(part)
            self.db.flush()
        if record.specifications:
            if part.specification is None:
                part.specification = PartSpecification()
            for key, value in record.specifications.items():
                if not hasattr(part.specification, key):
                    raise ValueError(f"Unknown part specification field: {key}")
                setattr(part.specification, key, value)
        self.db.flush()
        return part
