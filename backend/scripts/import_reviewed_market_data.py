"""Stage and explicitly promote a small, source-reviewed market dataset.

This is not an automatic production seed. Running without
``--confirm-reviewed`` only creates the review batch. The confirmation flag is
an operator assertion that the official product pages and fitment statements
listed below were reviewed on REVIEW_DATE.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.db.session import SessionLocal
from app.importers.normalization import normalize_identifier, normalize_part_number
from app.models.entities import (
    Brand,
    Compatibility,
    CompatibilityCandidate,
    CompatibilityEvidence,
    ExternalProduct,
    ImportBatch,
    Marketplace,
    MarketplaceOffer,
    Part,
    PartVariant,
    Watch,
)
from app.models.enums import (
    AvailabilitySource,
    CompatibilityCandidateStatus,
    CompatibilityStatus,
    EvidenceType,
    FitType,
    ImportItemStatus,
    ImportTargetType,
    MappingStatus,
    OfferLifecycleStatus,
    OfferSourceType,
    PartCategory,
    PartFitScope,
    SourceType,
    StockStatus,
    VerificationMethod,
    VerificationStatus,
)
from app.services.import_staging import ImportStagingService
from app.services.offers import normalize_offer_url, record_offer_price


REVIEW_DATE = "2026-08-20"
DATASET_NAME = f"Official manufacturer and Korean seller review {REVIEW_DATE} v2"

PRODUCTS = (
    {
        "manufacturer": "MiLTAT",
        "name": "Rollball 22mm Stainless Steel Bracelet for Seiko SKX007 SKX009 SKX011",
        "manufacturer_part_number": "SS221820B157",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.strapcode.com/collections/watch-bands-for-seiko-skx007/products/strapcode-watch-bands-metal-ss-bcl20-b157",
        "official_product_url": "https://www.strapcode.com/collections/watch-bands-for-seiko-skx007/products/strapcode-watch-bands-metal-ss-bcl20-b157",
        "description": "Official product page lists curved solid end pieces for Seiko SKX007, SKX009 and SKX011.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 4,
            "spring_bar_diameter_mm": 2.5,
            "length_mm": 188,
            "material": "Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Other",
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
        "manufacturer": "Uncle Straps",
        "name": "Executive Bracelet (SKX007)",
        "manufacturer_part_number": None,
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://unclestraps.com/products/new-executive-bracelet-skx007",
        "official_product_url": "https://unclestraps.com/products/new-executive-bracelet-skx007",
        "description": "Official product page lists SKX007 fitment and hollow or solid end-link options.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 3.7,
            "spring_bar_diameter_mm": 2.5,
            "length_mm": 175,
            "material": "Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Jubilee",
            "end_type": "Fitted",
        },
        "variants": (
            {"name": "Standard hollow end links", "end_type": "Fitted"},
            {"name": "Solid end links", "end_type": "Solid"},
        ),
        "watch_references": ("SKX007K1",),
        "marketplace": "Uncle Straps Official Store",
        "marketplace_base_url": "https://unclestraps.com",
        "price": "99.00",
        "currency": "USD",
        "availability": "ACTIVE_VERIFIED",
        "market_region": "US",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "Crafter Blue",
        "name": "Curved End Rubber Strap for Seiko SKX (CB05)",
        "manufacturer_part_number": "CB05",
        "category": "STRAP",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.crafterblue.com/products/curved-end-rubber-strap-for-seiko-skx007-cb05",
        "official_product_url": "https://www.crafterblue.com/products/curved-end-rubber-strap-for-seiko-skx007-cb05",
        "description": "Official product page lists SKX007/SKX009 and named SRPD references, with selectable colors.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 4.5,
            "length_mm": 210,
            "material": "Rubber",
            "end_type": "Fitted",
        },
        "variants": tuple(
            {"name": color, "material": "Rubber", "color": color, "end_type": "Fitted"}
            for color in ("Black", "Navy Blue", "Orange", "Green")
        ),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "Crafter Blue Official Store",
        "marketplace_base_url": "https://www.crafterblue.com",
        "price": "70.00",
        "currency": "USD",
        "availability": "ACTIVE_VERIFIED",
        "market_region": "HK",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "NMK302 SKX/SRPD Double Domed Sapphire Crystal (No Bevel Edge)",
        "manufacturer_part_number": "NMK302",
        "category": "CRYSTAL",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/en-au/products/nmk302-skx-double-domed-sapphire-crystal-no-bevel-edge",
        "official_product_url": "https://www.namokimods.com/en-au/products/nmk302-skx-double-domed-sapphire-crystal-no-bevel-edge",
        "description": "Official compatibility guide names SKX007, SKX009 and the Seiko 5 Sports SRPD range.",
        "specifications": {
            "outer_diameter_mm": 31.5,
            "material": "Sapphire",
            "shape": "Double Dome",
            "coating": "AR",
            "style": "For sloped bezel inserts",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "66.00",
        "currency": "AUD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "NMK304 SKX/SRPD Flat Sapphire Crystal",
        "manufacturer_part_number": "NMK304",
        "category": "CRYSTAL",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/en-eu/products/nmk304-skx007-srpd-flat-sapphire-crystal",
        "official_product_url": "https://www.namokimods.com/en-eu/products/nmk304-skx007-srpd-flat-sapphire-crystal",
        "description": "Official compatibility guide names SKX007, SKX009 and the Seiko 5 Sports SRPD range.",
        "specifications": {
            "outer_diameter_mm": 31.5,
            "material": "Sapphire",
            "shape": "Flat",
            "coating": "AR",
            "style": "For flat aftermarket bezel inserts",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "38.95",
        "currency": "EUR",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007/SRPD Slim Coin Edge Bezel Steel Finish",
        "manufacturer_part_number": "SKX-SLIM-COIN-STEEL",
        "category": "BEZEL",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/en-gb/products/skx007-srpd-slim-coin-edge-bezel-steel-finish",
        "official_product_url": "https://www.namokimods.com/en-gb/products/skx007-srpd-slim-coin-edge-bezel-steel-finish",
        "description": "Official page explicitly names SKX007/SKX009 and SRPD models and specifies a 120-click steel bezel.",
        "specifications": {
            "material": "316 Stainless Steel",
            "color": "Silver",
            "style": "Dive",
            "extra_specs": {"clicks": 120, "profile": "Slim Coin Edge"},
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "34.00",
        "currency": "GBP",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007/SRPD Ceramic Bezel Insert YM Style Black",
        "manufacturer_part_number": "SKX-BI-YM-BLACK",
        "category": "BEZEL_INSERT",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/products/ceramic-bezel-insert-ym-style-black",
        "official_product_url": "https://www.namokimods.com/products/ceramic-bezel-insert-ym-style-black",
        "description": "Official page explicitly lists SKX007/SKX009 and SRPD compatibility.",
        "specifications": {
            "material": "Ceramic",
            "color": "Black",
            "style": "Dive",
            "shape": "Sloped",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1", "SRPD55K1", "SRPD51K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "55.00",
        "currency": "SGD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX Sapphire Display Caseback Polished Finish",
        "manufacturer_part_number": "SKX-SAPPHIRE-CB-POLISHED",
        "category": "CASEBACK",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/products/skx-sapphire-display-caseback-polished-finish",
        "official_product_url": "https://www.namokimods.com/products/skx-sapphire-display-caseback-polished-finish",
        "description": "Official page lists SKX007, SKX009 and SKX013 compatibility and 200m testing.",
        "specifications": {
            "thickness_mm": 2.5,
            "material": "Stainless Steel and Sapphire",
            "color": "Silver",
            "extra_specs": {"water_resistance_m": 200},
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "45.00",
        "currency": "SGD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007 Crown Polished Finish",
        "manufacturer_part_number": "SKX-CROWN-POLISHED",
        "category": "CROWN",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://www.namokimods.com/products/skx-crown-polished-finish",
        "official_product_url": "https://www.namokimods.com/products/skx-crown-polished-finish",
        "description": "Official page identifies the product as an SKX007 crown and lists compatible Seiko movements.",
        "specifications": {
            "material": "316L Stainless Steel",
            "color": "Silver",
            "mounting_type": "Threaded screw-down",
            "extra_specs": {"gasket_count": 3, "pressure_test_m": 200},
        },
        "variants": (),
        "watch_references": ("SKX007K1",),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "34.00",
        "currency": "SGD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "namokiMODS",
        "name": "SKX007 Bezel Click Spring",
        "manufacturer_part_number": "8133-2879",
        "category": "OTHER",
        "subcategory": "CONSUMABLE",
        "fit_scope": "FAMILY_SPECIFIC",
        "source_url": "https://www.namokimods.com/products/skx007-bezel-click-spring",
        "official_product_url": "https://www.namokimods.com/products/skx007-bezel-click-spring",
        "description": "Official page states SKX007/SKX009 fitment and OEM part/case references.",
        "specifications": {
            "material": "Metal",
            "compatible_watch_model": "SKX007 / SKX009",
            "extra_specs": {"clicks": 120, "oem_case_reference": "7S26-0020"},
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "namokiMODS Official Store",
        "marketplace_base_url": "https://www.namokimods.com",
        "price": "10.00",
        "currency": "SGD",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "SG",
        "ships_to_korea": None,
        "domestic_shipping": False,
    },
    {
        "manufacturer": "Uncle Straps",
        "name": "Z199 Bracelet for Seiko SKX007",
        "manufacturer_part_number": "US-Z199-SKX007",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://unclestraps.com/collections/skx007-diver/products/new-z199-bracelet-seiko-skx",
        "official_product_url": "https://unclestraps.com/collections/skx007-diver/products/new-z199-bracelet-seiko-skx",
        "offer_url": "https://duvilee.com/product/%EC%97%89%ED%81%B4%EC%84%B8%EC%9D%B4%EC%BD%94-%EC%84%B8%EC%9D%B4%EC%BD%94-skx007-z199-%EB%B8%8C%EB%A0%88%EC%9D%B4%EC%8A%AC%EB%A6%BF-%EA%B5%AD%EB%82%B4%EB%B0%B0%EC%86%A1%C2%B7%EA%B3%B5%EC%8B%9D%ED%8C%8C%ED%8A%B8%EB%84%88/311/category/104/display/1/",
        "description": "Manufacturer page explicitly lists SKX007/SKX009; Korean seller page identifies domestic shipping and stock-selectable variants.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 2.8,
            "spring_bar_diameter_mm": 2.5,
            "length_mm": 180,
            "material": "316L Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Other",
            "end_type": "Fitted",
        },
        "variants": (
            {"name": "Standard Z199", "material": "316L Stainless Steel", "end_type": "Fitted"},
            {"name": "Super Z199", "material": "316L Stainless Steel", "end_type": "Solid"},
        ),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Duvilee",
        "marketplace_base_url": "https://duvilee.com",
        "price": "145000",
        "currency": "KRW",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "KR",
        "ships_to_korea": True,
        "domestic_shipping": True,
    },
    {
        "manufacturer": "Uncle Straps",
        "name": "Super Engineer Bracelet for Seiko SKX007",
        "manufacturer_part_number": "US-SE-SKX007",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://unclestraps.com/products/super-engineer-bracelet-skx007",
        "official_product_url": "https://unclestraps.com/products/super-engineer-bracelet-skx007",
        "offer_url": "https://duvilee.com/product/%EC%97%89%ED%81%B4%EC%84%B8%EC%9D%B4%EC%BD%94-%EC%84%B8%EC%9D%B4%EC%BD%94-skx007-%EC%8A%88%ED%8D%BC%EC%97%94%EC%A7%80%EB%8B%88%EC%96%B4-%EB%B8%8C%EB%A0%88%EC%9D%B4%EC%8A%AC%EB%A6%BF-%EA%B5%AD%EB%82%B4%EB%B0%B0%EC%86%A1%C2%B7%EA%B3%B5%EC%8B%9D%ED%8C%8C%ED%8A%B8%EB%84%88/200/category/104/display/1/",
        "description": "Manufacturer page explicitly lists SKX007/SKX009; Korean seller page is a domestic product-detail URL.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 4.4,
            "spring_bar_diameter_mm": 2.5,
            "length_mm": 185,
            "material": "316L Stainless Steel",
            "color": "Silver",
            "bracelet_type": "Engineer",
            "end_type": "Solid",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Duvilee",
        "marketplace_base_url": "https://duvilee.com",
        "price": "175000",
        "currency": "KRW",
        "availability": "ACTIVE_URL_ONLY",
        "market_region": "KR",
        "ships_to_korea": True,
        "domestic_shipping": True,
    },
    {
        "manufacturer": "Uncle Straps",
        "name": "Lincoln Bracelet for Seiko SKX007",
        "manufacturer_part_number": "US-LINCOLN-SKX007",
        "category": "BRACELET",
        "fit_scope": "MODEL_SPECIFIC",
        "source_url": "https://unclestraps.com/products/lincoln-bracelet-skx007-skx009",
        "official_product_url": "https://unclestraps.com/products/lincoln-bracelet-skx007-skx009",
        "offer_url": "https://duvilee.com/product/%EC%97%89%ED%81%B4%EC%84%B8%EC%9D%B4%EC%BD%94-%EC%84%B8%EC%9D%B4%EC%BD%94-skx007-%EB%A7%81%EC%BB%A8-%EB%B8%8C%EB%A0%88%EC%9D%B4%EC%8A%AC%EB%A6%BF-%EA%B5%AD%EB%82%B4%EB%B0%B0%EC%86%A1%C2%B7%EA%B3%B5%EC%8B%9D%ED%8C%8C%ED%8A%B8%EB%84%88/199/category/104/display/1/",
        "description": "Manufacturer page states solid-link SKX007/SKX009 fitment; Korean seller page identifies domestic shipping.",
        "specifications": {
            "width_mm": 22,
            "thickness_mm": 4.0,
            "spring_bar_diameter_mm": 2.5,
            "length_mm": 180,
            "material": "316L Stainless Steel",
            "color": "Silver",
            "bracelet_type": "President",
            "end_type": "Solid",
        },
        "variants": (),
        "watch_references": ("SKX007K1", "SKX009K1"),
        "marketplace": "Duvilee",
        "marketplace_base_url": "https://duvilee.com",
        "price": "175000",
        "currency": "KRW",
        "availability": "OUT_OF_STOCK",
        "market_region": "KR",
        "ships_to_korea": True,
        "domestic_shipping": True,
    },
)


def _part_for(db, row: dict) -> Part:
    number = row.get("manufacturer_part_number")
    if number:
        part = db.scalar(
            select(Part).where(
                Part.normalized_part_number
                == normalize_part_number(row["manufacturer"], number)
            )
        )
    else:
        part = db.scalar(
            select(Part).where(
                Part.manufacturer == row["manufacturer"],
                Part.official_product_url == row["official_product_url"],
            )
        )
    if part is None:
        raise RuntimeError(f"Approved import did not create {row['name']}")
    return part


def _watch_for(db, reference: str) -> Watch:
    watch = db.scalar(
        select(Watch).where(Watch.normalized_reference == normalize_identifier(reference))
    )
    if watch is None:
        raise RuntimeError(f"Watch reference is missing: {reference}")
    return watch


def upsert_reviewed_records(
    db,
    products: tuple[dict, ...] = PRODUCTS,
    review_date: str = REVIEW_DATE,
) -> None:
    now = datetime.now(UTC)
    for row in products:
        part = _part_for(db, row)
        part.verification_status = VerificationStatus.OFFICIAL_VERIFIED
        part.source_type = SourceType.MANUFACTURER
        part.source_url = row["source_url"]
        part.official_product_url = row["official_product_url"]
        for variant_data in row["variants"]:
            variant = db.scalar(
                select(PartVariant).where(
                    PartVariant.part_id == part.id,
                    PartVariant.name == variant_data["name"],
                )
            )
            if variant is None:
                variant = PartVariant(part=part, name=variant_data["name"])
                db.add(variant)
            variant.material = variant_data.get("material")
            variant.color = variant_data.get("color")
            variant.end_type = variant_data.get("end_type")
            variant.active = True

        marketplace = db.scalar(
            select(Marketplace).where(Marketplace.name == row["marketplace"])
        )
        if marketplace is None:
            marketplace = Marketplace(
                name=row["marketplace"],
                slug=row["marketplace"].lower().replace(" ", "-"),
                base_url=row["marketplace_base_url"],
                active=True,
            )
            db.add(marketplace)
            db.flush()
        offer_url = row.get("offer_url") or row["official_product_url"]
        external_id = row.get("manufacturer_part_number") or offer_url.rstrip("/").rsplit("/", 1)[-1]
        external = db.scalar(
            select(ExternalProduct).where(
                ExternalProduct.marketplace_id == marketplace.id,
                ExternalProduct.external_product_id == external_id,
            )
        )
        if external is None:
            external = ExternalProduct(
                marketplace=marketplace,
                external_product_id=external_id,
                raw_title=row["name"],
                raw_brand=row["manufacturer"],
                raw_model=row.get("manufacturer_part_number"),
                raw_specs=row["specifications"],
                raw_product_url=offer_url,
                mapped_part=part,
                mapping_confidence=Decimal("1.0000"),
                mapping_status=MappingStatus.MAPPED,
                fetched_at=now,
            )
            db.add(external)
            db.flush()

        normalized_url = normalize_offer_url(offer_url)
        offer = db.scalar(
            select(MarketplaceOffer).where(
                MarketplaceOffer.normalized_product_url == normalized_url
            )
        )
        if offer is None:
            offer = MarketplaceOffer(
                part=part,
                marketplace=marketplace,
                external_product_id=external_id,
                title=row["name"],
                product_url=offer_url,
                normalized_product_url=normalized_url,
                stock_status=StockStatus.IN_STOCK,
                source_type=OfferSourceType.ADMIN,
                is_sample=False,
            )
            db.add(offer)
            db.flush()
        offer.part = part
        offer.marketplace = marketplace
        offer.external_product_id = external_id
        offer.title = row["name"]
        offer.product_url = offer_url
        offer.normalized_product_url = normalized_url
        offer.price = Decimal(row["price"]) if row["price"] else None
        offer.currency = row["currency"]
        offer.lifecycle_status = OfferLifecycleStatus(row["availability"])
        offer.availability_source = AvailabilitySource.OFFICIAL_SELLER
        offer.availability_checked_at = now
        offer.url_checked_at = now
        offer.price_checked_at = now if offer.price is not None else None
        offer.last_checked_at = now
        offer.stock_status = StockStatus.IN_STOCK
        offer.market_region = row.get("market_region")
        offer.ships_to_korea = row.get("ships_to_korea")
        offer.domestic_shipping = bool(row.get("domestic_shipping", False))
        offer.shipping_origin = row.get("market_region")
        offer.shipping_info = (
            "Official store advertises international delivery; Korea eligibility must be confirmed at checkout."
            if row.get("market_region") not in (None, "KR")
            else None
        )
        if offer.lifecycle_status == OfferLifecycleStatus.ACTIVE_URL_ONLY:
            offer.stock_status = StockStatus.UNKNOWN
        elif offer.lifecycle_status == OfferLifecycleStatus.OUT_OF_STOCK:
            offer.stock_status = StockStatus.OUT_OF_STOCK
        offer.is_sample = False
        record_offer_price(db, offer)

        for reference in row["watch_references"]:
            watch = _watch_for(db, reference)
            candidate = db.scalar(
                select(CompatibilityCandidate).where(
                    CompatibilityCandidate.watch_id == watch.id,
                    CompatibilityCandidate.part_id == part.id,
                    CompatibilityCandidate.external_product_id == external.id,
                )
            )
            if candidate is None:
                candidate = CompatibilityCandidate(
                    watch=watch,
                    part=part,
                    external_product=external,
                )
                db.add(candidate)
            candidate.status = CompatibilityCandidateStatus.VERIFIED
            candidate.reason = "Official manufacturer product page explicitly names the watch model."
            candidate.evidence_snapshot = {
                "type": "MANUFACTURER_COMPATIBILITY",
                "source_url": row["source_url"],
                "review_date": review_date,
            }
            candidate.reviewed_at = now

            compatibility = db.scalar(
                select(Compatibility).where(
                    Compatibility.watch_id == watch.id,
                    Compatibility.part_id == part.id,
                )
            )
            if compatibility is None:
                compatibility = Compatibility(
                    watch=watch,
                    part=part,
                    compatibility_status=CompatibilityStatus.VERIFIED,
                    compatibility_score=100,
                    verification_method=VerificationMethod.MANUFACTURER,
                    fit_type=FitType.DIRECT,
                    rule_results=[],
                )
                db.add(compatibility)
                db.flush()
            compatibility.compatibility_status = CompatibilityStatus.VERIFIED
            compatibility.verification_method = VerificationMethod.MANUFACTURER
            compatibility.fit_type = FitType.DIRECT
            compatibility.notes = "Manufacturer fitment statement reviewed."
            compatibility.evidence_source = row["source_url"]
            compatibility.verified_at = now
            compatibility.rule_results = [{
                "rule": "manufacturer_fitment",
                "label": "Manufacturer fitment",
                "status": "passed",
                "explanation": "Official product page explicitly lists this watch.",
            }]
            evidence = db.scalar(
                select(CompatibilityEvidence).where(
                    CompatibilityEvidence.compatibility_id == compatibility.id,
                    CompatibilityEvidence.evidence_type == EvidenceType.MANUFACTURER_COMPATIBILITY,
                    CompatibilityEvidence.source_url == row["source_url"],
                )
            )
            if evidence is None:
                db.add(CompatibilityEvidence(
                    compatibility=compatibility,
                    evidence_type=EvidenceType.MANUFACTURER_COMPATIBILITY,
                    source_name=f"{row['manufacturer']} official product page",
                    source_url=row["source_url"],
                    note="Explicit model fitment statement reviewed.",
                    verified_at=now,
                ))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--confirm-reviewed",
        action="store_true",
        help="Approve the staged records and write verified fitment evidence.",
    )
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
                        if key not in {
                            "variants", "watch_references", "marketplace",
                            "marketplace_base_url", "price", "currency", "availability",
                        }
                    }
                    for row in PRODUCTS
                ],
            )
            print(f"Staged batch {batch.id} with {batch.row_count} rows")
        if not args.confirm_reviewed:
            print("Review in Admin, then rerun with --confirm-reviewed")
            return
        for item in batch.items:
            if item.status not in (ImportItemStatus.APPROVED, ImportItemStatus.REJECTED):
                ImportStagingService(db).approve(
                    item.id,
                    f"Official product page and fitment reviewed on {REVIEW_DATE}",
                )
        upsert_reviewed_records(db)
        print("Reviewed market records promoted idempotently")


if __name__ == "__main__":
    main()
