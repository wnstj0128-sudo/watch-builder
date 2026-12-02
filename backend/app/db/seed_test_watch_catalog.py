"""Idempotent development-only multi-brand catalog for search/UI verification."""

from decimal import Decimal

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.importers.watch import WatchImportRecord, WatchImporter
from app.models.enums import AliasType, DataCompleteness, VerificationStatus


TEST_WATCHES = (
    # Existing reviewed Seiko records are not overwritten by this seeder.
    dict(brand="CASIO", model="GA-2100-1A1", reference="GA-2100-1A1", collection="G-SHOCK", diameter="45.4", thickness="11.8", lug=None, movement="Module 5611", movement_type="Quartz"),
    dict(brand="CASIO", model="DW-5600E", reference="DW-5600E-1V", collection="G-SHOCK", diameter="42.8", thickness="13.4", lug=None, movement="Module 3229", movement_type="Quartz"),
    dict(brand="CASIO", model="AE-1200WH", reference="AE-1200WH-1A", collection="Casio Collection", diameter="42.1", thickness="12.5", lug=None, movement="Module 3299", movement_type="Quartz"),
    dict(brand="CITIZEN", model="NJ0150", reference="NJ0150-81L", collection="Tsuyosa", diameter="40", thickness="11.7", lug=None, movement="8210", movement_type="Automatic"),
    dict(brand="CITIZEN", model="BN0150", reference="BN0150-28E", collection="Promaster", diameter="44", thickness="12", lug="20", movement="E168", movement_type="Eco-Drive"),
    dict(brand="ORIENT", model="RA-AA0004E", reference="RA-AA0004E19B", collection="Kamasu", diameter="41.8", thickness="12.8", lug="22", movement="F6922", movement_type="Automatic"),
    dict(brand="ORIENT", model="RA-AA0006L", reference="RA-AA0006L19B", collection="Kamasu", diameter="41.8", thickness="12.8", lug="22", movement="F6922", movement_type="Automatic"),
    dict(brand="TISSOT", model="T137.407.11.041.00", reference="T137.407.11.041.00", collection="PRX", diameter="40", thickness="10.9", lug="12", movement="Powermatic 80", movement_type="Automatic"),
    dict(brand="OMEGA", model="Seamaster Diver 300M", reference="210.30.42.20.01.001", collection="Seamaster", diameter="42", thickness="13.6", lug="20", movement="8800", movement_type="Automatic"),
    dict(brand="ROLEX", model="Submariner Date", reference="126610LN", collection="Submariner", diameter="41", thickness=None, lug="21", movement="3235", movement_type="Automatic"),
    dict(brand="ROLEX", model="Submariner", reference="124060", collection="Submariner", diameter="41", thickness=None, lug="21", movement="3230", movement_type="Automatic"),
    dict(brand="HAMILTON", model="Khaki Field Mechanical", reference="H69439931", collection="Khaki Field", diameter="38", thickness="9.5", lug="20", movement="H-50", movement_type="Hand-wound"),
    dict(brand="LONGINES", model="Spirit Zulu Time", reference="L3.812.4.63.6", collection="Spirit", diameter="42", thickness="13.9", lug="22", movement="L844", movement_type="Automatic"),
    dict(brand="TUDOR", model="Black Bay 58", reference="M79030N-0001", collection="Black Bay", diameter="39", thickness="11.9", lug="20", movement="MT5402", movement_type="Automatic"),
    dict(brand="TAG HEUER", model="Carrera Date", reference="WBN2110.BA0639", collection="Carrera", diameter="39", thickness=None, lug=None, movement="Calibre 5", movement_type="Automatic"),
)


def seed_test_catalog(db) -> int:
    """Insert idempotent SAMPLE rows into a caller-owned development session."""
    if get_settings().is_production:
        raise RuntimeError("Test catalog seeding is disabled when APP_ENV=production")
    importer = WatchImporter(db)
    for row in TEST_WATCHES:
        specs = {
            "case_diameter_mm": Decimal(row["diameter"]) if row["diameter"] else None,
            "case_thickness_mm": Decimal(row["thickness"]) if row["thickness"] else None,
            "lug_width_mm": Decimal(row["lug"]) if row["lug"] else None,
            "extra_specs": {"data_status": "development_test_fixture"},
        }
        normalized_slug = "-".join(
            filter(None, "".join(character.lower() if character.isalnum() else " " for character in f'{row["brand"]} {row["reference"]}').split())
        )
        importer.import_record(WatchImportRecord(
            brand=row["brand"], model_name=row["model"], reference_number=row["reference"],
            slug=normalized_slug, collection=row["collection"], specifications=specs,
            movement_manufacturer=row["brand"], movement_caliber=row["movement"], movement_type=row["movement_type"],
            aliases=((f'{row["brand"]} {row["model"]}', AliasType.SEARCH_ALIAS),
                     (f'{row["brand"]} {row["reference"]}', AliasType.SEARCH_ALIAS)),
            verification_status=VerificationStatus.SAMPLE,
            data_completeness=DataCompleteness.PARTIAL,
        ))
    db.flush()
    return len(TEST_WATCHES)


def run() -> int:
    db = SessionLocal()
    try:
        count = seed_test_catalog(db)
        db.commit()
        return count
    finally:
        db.close()


if __name__ == "__main__":
    print(f"Seeded {run()} development test watches")
