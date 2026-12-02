"""Import source-reviewed SKX007 parts discovered on official product pages.

Availability is deliberately conservative: sold-out/backordered products are
not marked in stock, and unknown prices remain NULL.
"""

from __future__ import annotations

import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.entities import ImportBatch
from app.models.enums import ImportItemStatus, ImportTargetType, SourceType
from app.services.import_staging import ImportStagingService
from scripts.import_reviewed_market_data import upsert_reviewed_records


REVIEW_DATE = "2026-08-24"
DATASET_NAME = f"Official SKX007 market expansion {REVIEW_DATE}"

PRODUCTS = (
    {
        "manufacturer": "Crafter Blue",
        "name": "22mm CB10-F Black FKM Rubber Curved Lug Watch Band for Seiko SKX007",
        "manufacturer_part_number": "CB10-F-A-22A20BZZRU",
        "category": "STRAP",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.strapcode.com/collections/rubber-strap-curved-end/products/strapcode-watch-bands-cb10-f-a-22a20bzzru",
        "official_product_url": "https://www.strapcode.com/collections/rubber-strap-curved-end/products/strapcode-watch-bands-cb10-f-a-22a20bzzru",
        "description": "Official Strapcode product page lists SKX007, SKX009 and related same-curve references.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 4.5,
            "length_mm": 200,
            "spring_bar_diameter_mm": 1.78,
            "material": "FKM Rubber",
            "color": "Black",
            "end_type": "Fitted",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Strapcode Official Store",
        "marketplace_base_url": "https://www.strapcode.com",
        "price": None,
        "currency": "USD",
        "availability": "ACTIVE_VERIFIED",
        "market_region": "HK",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "MiLTAT",
        "name": "22mm Endmill Watch Band for Seiko SKX007 SKX009 SKX011",
        "manufacturer_part_number": "SS221803BPS033",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.strapcode.com/collections/seiko-skx-seiko-5/products/strapcode-watch-bands-metal-ss-bps03-bps033",
        "official_product_url": "https://www.strapcode.com/collections/seiko-skx-seiko-5/products/strapcode-watch-bands-metal-ss-bps03-bps033",
        "description": "Official product page identifies curved solid end pieces for SKX007, SKX009 and SKX011; listing was sold out at review.",
        "specifications": {
            "width_mm": 22,
            "spring_bar_diameter_mm": 2.5,
            "material": "Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Engineer",
            "end_type": "Fitted",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Strapcode Official Store",
        "marketplace_base_url": "https://www.strapcode.com",
        "price": None,
        "currency": "USD",
        "availability": "OUT_OF_STOCK",
        "market_region": "HK",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "MiLTAT",
        "name": "22mm Goma Beads of Rice Watch Band for Seiko SKX007 SKX009 SKX011",
        "manufacturer_part_number": "SS221820BPS133",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.strapcode.com/collections/all/products/strapcode-watch-bands-metal-ss-bcl20-bps133",
        "official_product_url": "https://www.strapcode.com/collections/all/products/strapcode-watch-bands-metal-ss-bcl20-bps133",
        "description": "Official product page lists fitted SKX007, SKX009 and SKX011 compatibility.",
        "specifications": {
            "width_mm": 22,
            "material": "Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Beads of Rice",
            "end_type": "Fitted",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Strapcode Official Store",
        "marketplace_base_url": "https://www.strapcode.com",
        "price": None,
        "currency": "USD",
        "availability": "ACTIVE_VERIFIED",
        "market_region": "HK",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007/SRPD Slim GMT Bezel Steel Finish",
        "manufacturer_part_number": "SKX-SLIM-GMT-STEEL",
        "category": "BEZEL",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/en-eu/collections/nh34-native-parts/products/skx007-srpd-slim-gmt-bezel-steel-finish",
        "official_product_url": "https://www.namokimods.com/en-eu/collections/nh34-native-parts/products/skx007-srpd-slim-gmt-bezel-steel-finish",
        "description": "Official product title and compatibility section identify the SKX007/SRPD platform; listing was backordered at review.",
        "specifications": {
            "material": "Stainless Steel",
            "color": "Silver",
            "style": "GMT",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "45.95",
        "currency": "EUR",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007/SRPD Knurled Bezel Polished Finish",
        "manufacturer_part_number": "SKX-KNURLED-BEZEL-POLISHED",
        "category": "BEZEL",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/products/skx-knurled-bezel-polished-finish",
        "official_product_url": "https://www.namokimods.com/products/skx-knurled-bezel-polished-finish",
        "description": "Official page explicitly lists SKX007, SKX009 and named SRPD references; listing was backordered at review.",
        "specifications": {
            "material": "Stainless Steel",
            "color": "Silver",
            "style": "Dive",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "49.00",
        "currency": "SGD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-reviewed", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        batch = db.scalar(select(ImportBatch).where(ImportBatch.source == DATASET_NAME))
        if batch is None:
            batch = ImportStagingService(db).stage(
                ImportTargetType.PART,
                DATASET_NAME,
                SourceType.MANUFACTURER,
                [
                    {
                        key: value
                        for key, value in row.items()
                        if key
                        not in {
                            "variants",
                            "watch_references",
                            "marketplace",
                            "marketplace_base_url",
                            "price",
                            "currency",
                            "availability",
                        }
                    }
                    for row in PRODUCTS
                ],
            )
            print(f"Staged batch {batch.id} with {batch.row_count} rows")
        if not args.confirm_reviewed:
            print("Review in Admin, then rerun with --confirm-reviewed")
            return
        service = ImportStagingService(db)
        for item in batch.items:
            if item.status not in (ImportItemStatus.APPROVED, ImportItemStatus.REJECTED):
                service.approve(item.id, f"Official page reviewed on {REVIEW_DATE}")
        upsert_reviewed_records(db, PRODUCTS, REVIEW_DATE)
        print("Reviewed market expansion promoted idempotently")


if __name__ == "__main__":
    main()
