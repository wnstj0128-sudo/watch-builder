import csv
from pathlib import Path
from decimal import Decimal

from sqlalchemy.orm import Session

from app.importers.watch.base import WatchImportRecord, WatchImporter, WatchMediaInput, WatchSourceInput
from app.models.enums import RightsStatus, SourceType, SourceVerificationStatus


def import_watch_csv(db: Session, path: Path) -> list[int]:
    """Imports neutral catalog fields; CSV rows never become verified automatically."""
    ids: list[int] = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            specs = {
                key: Decimal(row[key])
                for key in ("case_diameter_mm", "case_thickness_mm", "lug_width_mm", "lug_to_lug_mm")
                if row.get(key)
            }
            if row.get("water_resistance_m"):
                specs["water_resistance_m"] = int(row["water_resistance_m"])
            source_url = row.get("source_url") or ""
            source_type = SourceType(row.get("source_type") or SourceType.UNKNOWN)
            sources = () if not source_url else (WatchSourceInput(
                field_name="catalog_record", value=row["reference_number"], source_type=source_type,
                source_name=row.get("source_name") or "CSV import", source_url=source_url,
                verification_status=SourceVerificationStatus.UNVERIFIED,
            ),)
            media = () if not row.get("image_url") else (WatchMediaInput(
                image_url=row["image_url"], thumbnail_url=row.get("thumbnail_url") or None,
                source_type=source_type, source_name=row.get("source_name") or "CSV import",
                source_url=source_url or row["image_url"],
                rights_status=RightsStatus(row.get("rights_status") or RightsStatus.UNKNOWN),
                is_primary=(row.get("is_primary") or "").lower() in {"1", "true", "yes"},
            ),)
            watch = WatchImporter(db).import_record(WatchImportRecord(
                brand=row["brand"], model_name=row["model_name"], reference_number=row["reference_number"],
                slug=row["slug"], description=row.get("description") or None,
                specifications=specs, sources=sources, media=media,
            ))
            ids.append(watch.id)
    db.commit()
    return ids
