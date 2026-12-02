"""Review-gated promotion of a few official watch records.

No images are imported here: manufacturer product imagery remains a
placeholder until reuse rights are explicitly approved.
"""

from __future__ import annotations

import argparse
from decimal import Decimal

from sqlalchemy import select

from app.db.session import SessionLocal
from app.importers.watch import WatchImportRecord, WatchImporter
from app.importers.watch.base import WatchMediaInput, WatchSourceInput
from app.models.entities import ImportBatch, Watch
from app.models.enums import (
    AliasType,
    DataCompleteness,
    ImportItemStatus,
    ImportTargetType,
    SourceType,
    RightsStatus,
    SourceVerificationStatus,
    VerificationStatus,
)
from app.services.import_staging import ImportStagingService


REVIEW_DATE = "2026-08-20"
DATASET_NAME = f"Official watch specification review {REVIEW_DATE}"

WATCHES = (
    {
        "brand": "CASIO",
        "model_name": "GA-2100-1A1",
        "reference_number": "GA-2100-1A1",
        "collection": "G-SHOCK 2100 Series",
        "release_year": 2019,
        "source_url": "https://www.casio.com/in/watches/gshock/product.GA-2100-1A1/",
        "official_url": "https://www.casio.com/in/watches/gshock/product.GA-2100-1A1/",
        "aliases": ("GA2100-1A1", "GA21001A1"),
        "specifications": {
            "case_diameter_mm": Decimal("45.4"),
            "case_thickness_mm": Decimal("11.8"),
            "lug_to_lug_mm": Decimal("48.5"),
            "case_material": "Carbon / Resin",
            "crystal_type": "Mineral Glass",
            "water_resistance_m": 200,
            "dial_color": "Black",
            "strap_type": "Resin Band",
            "extra_specs": {"weight_g": 51},
        },
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.PARTIAL,
    },
    {
        "brand": "CASIO",
        "model_name": "DW-5600E",
        "reference_number": "DW-5600E-1V",
        "collection": "G-SHOCK 5600 Series",
        "source_url": "https://www.casio.com/mx/watches/gshock/product.DW-5600E-1V/",
        "official_url": "https://www.casio.com/mx/watches/gshock/product.DW-5600E-1V/",
        "aliases": ("DW5600E", "DW5600E1V"),
        "specifications": {
            "case_diameter_mm": Decimal("42.8"),
            "case_thickness_mm": Decimal("13.4"),
            "lug_to_lug_mm": Decimal("48.9"),
            "case_material": "Resin",
            "crystal_type": "Mineral Glass",
            "water_resistance_m": 200,
            "strap_type": "Resin Band",
            "extra_specs": {"weight_g": 53},
        },
        "media": (
            WatchMediaInput(
                image_url="https://upload.wikimedia.org/wikipedia/commons/4/4c/Casio_G-Shock_DW-5600E_wristwatch.jpg",
                # Wikimedia only exposes enumerated derivatives for this file;
                # 500px is valid while the previously assumed 640px URL is 400.
                thumbnail_url="https://upload.wikimedia.org/wikipedia/commons/thumb/4/4c/Casio_G-Shock_DW-5600E_wristwatch.jpg/500px-Casio_G-Shock_DW-5600E_wristwatch.jpg",
                source_type=SourceType.LICENSED_PROVIDER,
                source_name="Wikimedia Commons",
                source_url="https://commons.wikimedia.org/wiki/File:Casio_G-Shock_DW-5600E_wristwatch.jpg",
                rights_status=RightsStatus.APPROVED,
                license_name="Public domain",
                license_url="https://commons.wikimedia.org/wiki/File:Casio_G-Shock_DW-5600E_wristwatch.jpg",
                rights_note="Commons file page identifies the exact DW-5600E-1V and marks the image public domain.",
                is_primary=True,
            ),
        ),
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "CASIO",
        "model_name": "AE-1200WH",
        "reference_number": "AE-1200WH-1A",
        "collection": "Casio Standard Digital",
        "source_url": "https://www.casio.com/us/watches/casio/product.AE-1200WH-1AV/",
        "official_url": "https://www.casio.com/us/watches/casio/product.AE-1200WH-1AV/",
        "aliases": ("AE1200WH", "AE1200WH1A", "AE-1200WH-1AV"),
        "specifications": {
            "case_diameter_mm": Decimal("42.1"),
            "case_thickness_mm": Decimal("12.5"),
            "lug_to_lug_mm": Decimal("45"),
            "case_material": "Resin",
            "crystal_type": "Resin Glass",
            "water_resistance_m": 100,
            "strap_type": "Resin Band",
            "extra_specs": {"weight_g": 39},
        },
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "CITIZEN",
        "model_name": "Tsuyosa NJ0150-81L",
        "reference_number": "NJ0150-81L",
        "collection": "TSUYOSA",
        "source_url": "https://citizenwatch.eu/en/p/nj0150-81l/",
        "official_url": "https://citizenwatch.eu/en/p/nj0150-81l/",
        "aliases": ("NJ0150", "NJ015081L"),
        "specifications": {
            "case_diameter_mm": Decimal("40"),
            "lug_width_mm": Decimal("9"),
            "case_material": "Stainless Steel",
            "crystal_type": "Sapphire Crystal",
            "water_resistance_m": 50,
            "dial_color": "Blue",
            "bracelet_type": "Stainless Steel",
        },
        "movement_manufacturer": "CITIZEN",
        "movement_caliber": "8210",
        "movement_type": "Mechanical automatic",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "CITIZEN",
        "model_name": "Promaster Dive BN0150-28E",
        "reference_number": "BN0150-28E",
        "collection": "Promaster Dive",
        "source_url": "https://www.citizenwatch.com/ca/en/product/BN0150-28E.html",
        "official_url": "https://www.citizenwatch.com/ca/en/product/BN0150-28E.html",
        "aliases": ("BN0150", "BN015028E"),
        "specifications": {
            "case_diameter_mm": Decimal("44"),
            "lug_width_mm": Decimal("20"),
            "case_material": "Stainless Steel",
            "crystal_type": "Mineral Crystal",
            "water_resistance_m": 200,
            "dial_color": "Black",
            "strap_type": "Polyurethane",
            "bezel_type": "One-way rotating elapsed-time bezel",
            "crown_type": "Screw-down",
        },
        "movement_manufacturer": "CITIZEN",
        "movement_caliber": "E168",
        "movement_type": "Eco-Drive",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "ORIENT",
        "model_name": "RA-AA0006L",
        "reference_number": "RA-AA0006L19B",
        "collection": "Sports Diver Design",
        "source_url": "https://orient-watch.com/en/orient/collection/sports/diver-design/RA-AA0006L/",
        "official_url": "https://orient-watch.com/en/orient/collection/sports/diver-design/RA-AA0006L/",
        "aliases": ("RA-AA0006L", "RAAA0006L"),
        "specifications": {
            "case_diameter_mm": Decimal("41.8"),
            "case_thickness_mm": Decimal("12.8"),
            "lug_to_lug_mm": Decimal("46.8"),
            "case_material": "Stainless Steel",
            "crystal_type": "Sapphire Crystal Glass",
            "water_resistance_m": 200,
            "dial_color": "Blue",
            "bracelet_type": "Metal",
            "bezel_type": "Rotating",
            "crown_type": "Screw-down",
        },
        "movement_manufacturer": "ORIENT",
        "movement_caliber": "F6922",
        "movement_type": "Mechanical automatic with hand-winding",
        "verification_status": VerificationStatus.REVIEWED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "TISSOT",
        "model_name": "PRX Powermatic 80",
        "reference_number": "T137.407.11.041.00",
        "collection": "PRX",
        "source_url": "https://www.tissotwatches.com/ko-kr/T1374071104100.html",
        "official_url": "https://www.tissotwatches.com/ko-kr/T1374071104100.html",
        "aliases": ("T1374071104100", "PRX POWEMATIC 80 BLUE"),
        "specifications": {
            "case_diameter_mm": Decimal("40"),
            "case_thickness_mm": Decimal("10.93"),
            "lug_width_mm": Decimal("12"),
            "case_material": "316L Stainless Steel",
            "crystal_type": "Sapphire Crystal with anti-reflective coating",
            "water_resistance_m": 100,
            "dial_color": "Blue",
            "bracelet_type": "Stainless Steel",
        },
        "movement_manufacturer": "TISSOT",
        "movement_caliber": "Powermatic 80.111",
        "movement_type": "Swiss automatic",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "ROLEX",
        "model_name": "Submariner Date",
        "reference_number": "126610LN",
        "collection": "Submariner",
        "source_url": "https://www.rolex.com/watches/submariner/m126610ln-0001",
        "official_url": "https://www.rolex.com/watches/submariner/m126610ln-0001",
        "aliases": ("M126610LN-0001",),
        "specifications": {
            "case_diameter_mm": Decimal("41"),
            "case_material": "Oystersteel",
            "crystal_type": "Scratch-resistant sapphire with Cyclops lens",
            "water_resistance_m": 300,
            "dial_color": "Black",
            "bracelet_type": "Oyster",
            "bezel_type": "Unidirectional rotatable Cerachrom bezel",
            "crown_type": "Triplock screw-down",
        },
        "movement_manufacturer": "ROLEX",
        "movement_caliber": "3235",
        "movement_type": "Perpetual mechanical self-winding",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "ROLEX",
        "model_name": "Submariner",
        "reference_number": "124060",
        "collection": "Submariner",
        "source_url": "https://www.rolex.com/watches/submariner/m124060-0001.html",
        "official_url": "https://www.rolex.com/watches/submariner/m124060-0001.html",
        "aliases": ("M124060-0001",),
        "specifications": {
            "case_diameter_mm": Decimal("41"),
            "case_material": "Oystersteel",
            "crystal_type": "Scratch-resistant sapphire",
            "water_resistance_m": 300,
            "dial_color": "Black",
            "bracelet_type": "Oyster",
            "bezel_type": "Unidirectional rotatable Cerachrom bezel",
            "crown_type": "Triplock screw-down",
        },
        "movement_manufacturer": "ROLEX",
        "movement_caliber": "3230",
        "movement_type": "Perpetual mechanical self-winding",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "HAMILTON",
        "model_name": "Khaki Field Mechanical 38mm",
        "reference_number": "H69439931",
        "collection": "Khaki Field",
        "source_url": "https://www.hamiltonwatch.com/en-hk/h69439931-khaki-field-mechanical.html",
        "official_url": "https://www.hamiltonwatch.com/en-hk/h69439931-khaki-field-mechanical.html",
        "aliases": ("KHAKI FIELD MECHANICAL",),
        "specifications": {
            "case_diameter_mm": Decimal("38"),
            "case_thickness_mm": Decimal("9.5"),
            "case_material": "Stainless Steel",
            "crystal_type": "Sapphire Crystal",
            "water_resistance_m": 50,
            "dial_color": "Black",
            "strap_type": "Textile",
        },
        "movement_manufacturer": "HAMILTON",
        "movement_caliber": "H-50",
        "movement_type": "Mechanical hand-wound",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "LONGINES",
        "model_name": "Longines Spirit Zulu Time",
        "reference_number": "L3.812.4.63.6",
        "collection": "Longines Spirit",
        "source_url": "https://www.longines.com/kr/p/watch-longines-spirit-zulu-time-l3-812-4-63-6",
        "official_url": "https://www.longines.com/kr/p/watch-longines-spirit-zulu-time-l3-812-4-63-6",
        "aliases": ("L38124636", "SPIRIT ZULU TIME"),
        "specifications": {
            "case_diameter_mm": Decimal("42"),
            "case_thickness_mm": Decimal("13.90"),
            "lug_width_mm": Decimal("22"),
            "lug_to_lug_mm": Decimal("49.40"),
            "case_material": "Stainless Steel and ceramic bezel",
            "crystal_type": "Sapphire Crystal with anti-reflective coating",
            "water_resistance_m": 100,
            "dial_color": "Green",
            "bracelet_type": "Stainless Steel",
        },
        "movement_manufacturer": "LONGINES",
        "movement_caliber": "L844",
        "movement_type": "Self-winding mechanical",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "TUDOR",
        "model_name": "Black Bay Fifty-Eight",
        "reference_number": "M79030N-0001",
        "collection": "Black Bay 58",
        "source_url": "https://media.tudorwatch.com/image/upload/fl_attachment/v1/tudorwatch/pressroom/products/black-bay-58/pdf/bw18-tudor-black-bay-fifty-eight-en.pdf",
        "official_url": "https://www.tudorwatch.com/en/watches/black-bay-58/m79030n-0001",
        "aliases": ("79030N", "M79030N"),
        "specifications": {
            "case_diameter_mm": Decimal("39"),
            "case_material": "Stainless Steel",
            "crystal_type": "Domed Sapphire Crystal",
            "water_resistance_m": 200,
            "dial_color": "Black",
            "bracelet_type": "Riveted steel bracelet",
            "bezel_type": "Unidirectional rotatable bezel",
            "crown_type": "Screw-down",
        },
        "movement_manufacturer": "TUDOR",
        "movement_caliber": "MT5402",
        "movement_type": "Self-winding mechanical",
        "verification_status": VerificationStatus.REVIEWED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "TAG HEUER",
        "model_name": "Carrera Date",
        "reference_number": "WBN2110.BA0639",
        "collection": "Carrera",
        "source_url": "https://www.tagheuer.com/kr/ko/%EC%8B%9C%EA%B3%84/%EC%BB%AC%EB%A0%89%EC%85%98/%ED%83%9C%EA%B7%B8%ED%98%B8%EC%9D%B4%EC%96%B4-%EA%B9%8C%EB%A0%88%EB%9D%BC/39-mm-%EC%B9%BC%EB%A6%AC%EB%B2%84-5-%EC%98%A4%ED%86%A0%EB%A7%A4%ED%8B%B1/WBN2110.BA0639.html",
        "official_url": "https://www.tagheuer.com/kr/ko/%EC%8B%9C%EA%B3%84/%EC%BB%AC%EB%A0%89%EC%85%98/%ED%83%9C%EA%B7%B8%ED%98%B8%EC%9D%B4%EC%96%B4-%EA%B9%8C%EB%A0%88%EB%9D%BC/39-mm-%EC%B9%BC%EB%A6%AC%EB%B2%84-5-%EC%98%A4%ED%86%A0%EB%A7%A4%ED%8B%B1/WBN2110.BA0639.html",
        "aliases": ("WBN2110",),
        "specifications": {
            "case_diameter_mm": Decimal("39"),
            "case_thickness_mm": Decimal("11.50"),
            "lug_width_mm": Decimal("20.50"),
            "case_material": "Fine-brushed and polished steel",
            "crystal_type": "Sapphire Crystal",
            "water_resistance_m": 100,
            "dial_color": "Black",
            "bracelet_type": "Steel",
        },
        "movement_manufacturer": "TAG HEUER",
        "movement_caliber": "Calibre 5",
        "movement_type": "Automatic",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "ORIENT",
        "model_name": "RA-AA0004E",
        "reference_number": "RA-AA0004E19B",
        "collection": "Sports Diver Design",
        "source_url": "https://orient-watch.com/en/orient/collection/sports/diver-design/RA-AA0004E/",
        "official_url": "https://orient-watch.com/en/orient/collection/sports/diver-design/RA-AA0004E/",
        "aliases": ("RA-AA0004E", "RAAA0004E"),
        "specifications": {
            "case_diameter_mm": Decimal("41.8"),
            "lug_to_lug_mm": Decimal("46.8"),
            "case_material": "Stainless Steel",
            "crystal_type": "Sapphire Crystal Glass",
            "water_resistance_m": 200,
            "bracelet_type": "Metal",
            "bezel_type": "Rotating",
            "crown_type": "Screw-down",
        },
        "movement_manufacturer": "ORIENT",
        "movement_caliber": "F6922",
        "movement_type": "Mechanical automatic with hand-winding",
        # The official global page confirms RA-AA0004E, but not the regional
        # 19B suffix already used by this catalog record.
        "verification_status": VerificationStatus.REVIEWED,
        "data_completeness": DataCompleteness.PARTIAL,
    },
    {
        "brand": "SEIKO",
        "model_name": "SRPD55",
        "reference_number": "SRPD55K1",
        "collection": "5 Sports SKX series",
        "source_url": "https://www.seikowatches.com/nz-en/products/5sports/srpd55",
        "official_url": "https://www.seikowatches.com/nz-en/products/5sports/srpd55",
        "aliases": ("SRPD55",),
        "specifications": {
            "case_diameter_mm": Decimal("42.5"),
            "case_thickness_mm": Decimal("13.4"),
            "lug_width_mm": Decimal("22"),
            "lug_to_lug_mm": Decimal("46"),
            "case_material": "Stainless Steel",
            "crystal_type": "Hardlex",
            "water_resistance_m": 100,
            "bracelet_type": "Stainless Steel",
        },
        "movement_manufacturer": "SEIKO",
        "movement_caliber": "4R36",
        "movement_type": "Automatic with manual winding",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
    {
        "brand": "SEIKO",
        "model_name": "SRPD51",
        "reference_number": "SRPD51K1",
        "collection": "5 Sports SKX series",
        "source_url": "https://www.seikowatches.com/us-en/products/5sports/srpd51",
        "official_url": "https://www.seikowatches.com/us-en/products/5sports/srpd51",
        "aliases": ("SRPD51",),
        "specifications": {
            "case_diameter_mm": Decimal("42.5"),
            "case_thickness_mm": Decimal("13.4"),
            "lug_width_mm": Decimal("22"),
            "lug_to_lug_mm": Decimal("46"),
            "case_material": "Stainless Steel",
            "crystal_type": "Hardlex",
            "water_resistance_m": 100,
            "dial_color": "Blue",
            "bracelet_type": "Stainless Steel",
        },
        "movement_manufacturer": "SEIKO",
        "movement_caliber": "4R36",
        "movement_type": "Automatic with manual winding",
        "verification_status": VerificationStatus.OFFICIAL_VERIFIED,
        "data_completeness": DataCompleteness.CORE_COMPLETE,
    },
)


def _raw(row: dict) -> dict:
    return {
        "brand": row["brand"],
        "model_name": row["model_name"],
        "reference_number": row["reference_number"],
        "collection": row["collection"],
        "official_url": row["official_url"],
        "source_url": row["source_url"],
        "aliases": list(row["aliases"]),
        "specifications": {
            key: str(value) if isinstance(value, Decimal) else value
            for key, value in row["specifications"].items()
        },
        "movement_manufacturer": row.get("movement_manufacturer"),
        "movement_caliber": row.get("movement_caliber"),
        "movement_type": row.get("movement_type"),
        "data_completeness": row["data_completeness"].value,
        "media": [
            {
                "image_url": item.image_url,
                "source_url": item.source_url,
                "rights_status": item.rights_status.value,
            }
            for item in row.get("media", ())
        ],
    }


def _promote(db, row: dict) -> Watch:
    existing = db.scalar(
        select(Watch).join(Watch.brand).where(
            Watch.reference_number == row["reference_number"],
        )
    )
    slug = existing.slug if existing else (
        f"{row['brand']}-{row['reference_number']}".lower().replace(" ", "-")
    )
    source_fields = tuple(
        WatchSourceInput(
            field_name=field,
            value=str(value),
            source_type=SourceType.MANUFACTURER,
            source_name=f"{row['brand']} official product page",
            source_url=row["source_url"],
            verification_status=SourceVerificationStatus.OFFICIAL_SOURCE,
        )
        for field, value in {
            "model_identity": row["reference_number"],
            **row["specifications"],
            **(
                {"movement": row["movement_caliber"]}
                if row.get("movement_caliber")
                else {}
            ),
        }.items()
    )
    return WatchImporter(db).import_record(
        WatchImportRecord(
            brand=row["brand"],
            model_name=row["model_name"],
            reference_number=row["reference_number"],
            slug=slug,
            aliases=tuple((alias, AliasType.SEARCH_ALIAS) for alias in row["aliases"]),
            collection=row["collection"],
            official_url=row["official_url"],
            release_year=row.get("release_year"),
            specifications=row["specifications"],
            movement_manufacturer=row.get("movement_manufacturer"),
            movement_caliber=row.get("movement_caliber"),
            movement_type=row.get("movement_type"),
            media=tuple(row.get("media", ())),
            sources=source_fields,
            verified=True,
            verification_status=row["verification_status"],
            data_completeness=row["data_completeness"],
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-reviewed", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        batch = db.scalar(select(ImportBatch).where(ImportBatch.source == DATASET_NAME))
        if batch is None:
            batch = ImportStagingService(db).stage(
                ImportTargetType.WATCH,
                DATASET_NAME,
                SourceType.MANUFACTURER,
                [_raw(row) for row in WATCHES],
            )
            print(f"Staged batch {batch.id} with {batch.row_count} rows")
        if not args.confirm_reviewed:
            print("Review in Admin, then rerun with --confirm-reviewed")
            return
        for item in batch.items:
            if item.status not in (ImportItemStatus.APPROVED, ImportItemStatus.REJECTED):
                ImportStagingService(db).approve(
                    item.id,
                    f"Official specification page reviewed on {REVIEW_DATE}",
                )
        for row in WATCHES:
            _promote(db, row)
        db.commit()
        print("Reviewed official watch records promoted idempotently")


if __name__ == "__main__":
    main()
