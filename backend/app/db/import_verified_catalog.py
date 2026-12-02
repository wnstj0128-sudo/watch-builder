"""Idempotent, manually reviewed real-data import. Run after Alembic upgrade."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.db.session import SessionLocal
from app.importers.part import PartImportRecord, PartImporter
from app.importers.watch import WatchImportRecord, WatchImporter
from app.importers.watch.base import WatchMediaInput, WatchSourceInput
from app.models.entities import Compatibility, CompatibilityEvidence, ExternalProduct, Marketplace, MarketplaceOffer, PartMedia, Watch
from app.models.enums import (
    AliasType, CompatibilityStatus, EvidenceType, FitType, OfferLifecycleStatus, OfferSourceType,
    MappingStatus, PartCategory, RightsStatus, SourceType, SourceVerificationStatus, StockStatus,
    VerificationMethod,
)


SEIKO_OFFICIAL = "Seiko Watch Corporation"
STRAPCODE_PRODUCT_URL = "https://www.strapcode.com/collections/watch-bands-for-seiko-skx007/products/strapcode-watch-bands-metal-ss-bcl20-b157"


def _upsert_compatibility(db, watch: Watch, part, note: str) -> Compatibility:
    item = db.scalar(select(Compatibility).where(Compatibility.watch_id == watch.id, Compatibility.part_id == part.id))
    if item is None:
        item = Compatibility(
            watch=watch, part=part, compatibility_status=CompatibilityStatus.VERIFIED,
            compatibility_score=100, verification_method=VerificationMethod.MANUFACTURER,
            fit_type=FitType.DIRECT, notes=note, evidence_source=STRAPCODE_PRODUCT_URL,
            rule_results=[
                {"rule": "manufacturer_fitment", "label": "Manufacturer fitment", "status": "PASS", "explanation": note},
                {"rule": "lug_width", "label": "Lug width", "status": "PASS", "expected": 22, "actual": 22, "explanation": "22 mm lug width"},
                {"rule": "spring_bar", "label": "Spring bar", "status": "PASS", "expected": 2.5, "actual": 2.5, "explanation": "2.5 mm included spring bars"},
            ], verified_at=datetime.now(UTC),
        )
        db.add(item)
        db.flush()
    evidence = db.scalar(select(CompatibilityEvidence).where(
        CompatibilityEvidence.compatibility_id == item.id,
        CompatibilityEvidence.source_url == STRAPCODE_PRODUCT_URL,
    ))
    if evidence is None:
        db.add(CompatibilityEvidence(
            compatibility=item, evidence_type=EvidenceType.MANUFACTURER_COMPATIBILITY,
            source_name="Strapcode / MiLTAT official product page", source_url=STRAPCODE_PRODUCT_URL,
            note=note, verified_at=datetime.now(UTC),
        ))
    return item


def run() -> None:
    db = SessionLocal()
    try:
        watch_importer = WatchImporter(db)
        skx007 = watch_importer.import_record(WatchImportRecord(
            brand="SEIKO", model_name="SKX007", reference_number="SKX007K1", slug="seiko-skx007",
            aliases=(("SKX-007", AliasType.SEARCH_ALIAS), ("SKX 007", AliasType.SEARCH_ALIAS),
                     ("Seiko SKX007", AliasType.SEARCH_ALIAS), ("SKX007K", AliasType.MARKET_REFERENCE)),
            sources=(WatchSourceInput(
                field_name="model_identity", value="SKX007", source_type=SourceType.MANUFACTURER,
                source_name=SEIKO_OFFICIAL,
                source_url="https://www.seikowatches.com/uk-en/products/5sports/special/heritage_in_motion/skx_series/",
                verification_status=SourceVerificationStatus.OFFICIAL_SOURCE,
            ),),
            media=(WatchMediaInput(
                image_url="https://upload.wikimedia.org/wikipedia/commons/b/bc/Seiko_SKX007.jpg",
                thumbnail_url="https://upload.wikimedia.org/wikipedia/commons/thumb/b/bc/Seiko_SKX007.jpg/960px-Seiko_SKX007.jpg",
                source_type=SourceType.LICENSED_PROVIDER, source_name="Wikimedia Commons",
                source_url="https://commons.wikimedia.org/wiki/File:Seiko_SKX007.jpg",
                rights_status=RightsStatus.APPROVED, attribution_name="Ashley Pomeroy",
                license_name="CC BY-SA 4.0", license_url="https://creativecommons.org/licenses/by-sa/4.0/",
                rights_note="Author attribution and ShareAlike license recorded.", is_primary=True,
                width=3744, height=5616,
            ),), verified=True,
        ))
        skx009 = watch_importer.import_record(WatchImportRecord(
            brand="SEIKO", model_name="SKX009", reference_number="SKX009K1", slug="seiko-skx009",
            aliases=(("SKX-009", AliasType.SEARCH_ALIAS), ("SKX 009", AliasType.SEARCH_ALIAS),
                     ("Seiko SKX009", AliasType.SEARCH_ALIAS), ("SKX009K", AliasType.MARKET_REFERENCE)),
            verified=False,
        ))
        for model in ("SRPD55", "SRPD51"):
            url = f"https://www.seikowatches.com/us-en/products/5sports/{model.lower()}"
            official_image = f"https://www.seikowatches.com/us-en/-/media/Images/Product--Image/All/Seiko/2022/02/20/02/14/{model}K1/{model}K1.png?mh=1200&mw=1200"
            watch_importer.import_record(WatchImportRecord(
                brand="SEIKO", model_name=model, reference_number=f"{model}K1", slug=f"seiko-{model.lower()}",
                aliases=((f"{model}-K1", AliasType.SEARCH_ALIAS), (f"Seiko {model}", AliasType.SEARCH_ALIAS)),
                specifications={"case_diameter_mm": Decimal("42.5"), "case_thickness_mm": Decimal("13.4"),
                                "lug_width_mm": Decimal("22"), "lug_to_lug_mm": Decimal("46"),
                                "crystal_type": "Hardlex", "water_resistance_m": 100},
                sources=tuple(WatchSourceInput(
                    field_name=field_name, value=value, source_type=SourceType.MANUFACTURER,
                    source_name=SEIKO_OFFICIAL, source_url=url,
                    verification_status=SourceVerificationStatus.OFFICIAL_SOURCE,
                ) for field_name, value in (
                    ("case_diameter_mm", "42.5"), ("case_thickness_mm", "13.4"),
                    ("lug_width_mm", "22"), ("lug_to_lug_mm", "46"),
                    ("crystal_type", "Hardlex"), ("water_resistance_m", "100"), ("movement", "4R36"),
                )),
                media=(WatchMediaInput(
                    image_url=official_image, source_type=SourceType.MANUFACTURER,
                    source_name=SEIKO_OFFICIAL, source_url=url, rights_status=RightsStatus.RESTRICTED,
                    rights_note="Seiko website terms do not grant redistribution; metadata retained for review only.",
                ),), verified=True,
            ))

        part = PartImporter(db).import_record(PartImportRecord(
            manufacturer="MiLTAT", name="Rollball 22mm Stainless Steel Bracelet for Seiko SKX007 SKX009 SKX011",
            manufacturer_part_number="SS221820B157", category=PartCategory.BRACELET,
            official_product_url=STRAPCODE_PRODUCT_URL, source_type=SourceType.MANUFACTURER,
            source_url=STRAPCODE_PRODUCT_URL,
            description="Curved solid-end 316L stainless-steel Rollball bracelet made for listed Seiko SKX models.",
            specifications={"width_mm": Decimal("22"), "thickness_mm": Decimal("4"),
                            "spring_bar_diameter_mm": Decimal("2.5"), "material": "316L stainless steel",
                            "mounting_type": "Fitted curved end link", "end_type": "Curved solid end",
                            "extra_specs": {"buckle_width_mm": 18, "length_mm": 188}}, verified=True,
        ))
        if not db.scalar(select(PartMedia).where(PartMedia.part_id == part.id)):
            db.add(PartMedia(
                part=part,
                image_url="https://www.strapcode.com/cdn/shop/products/strapcode-watch-bands-SS221820B157-1_1600x.jpg?v=1747618490",
                source_type=SourceType.MANUFACTURER, source_name="Strapcode / MiLTAT",
                source_url=STRAPCODE_PRODUCT_URL, rights_status=RightsStatus.REVIEW_REQUIRED,
                rights_note="Product page image rights were not explicitly licensed for reuse; not public in production.",
                is_primary=True,
            ))
        _upsert_compatibility(db, skx007, part, "MiLTAT product page explicitly lists Seiko SKX007 and item SS221820B157.")
        _upsert_compatibility(db, skx009, part, "MiLTAT product page explicitly lists Seiko SKX009 and item SS221820B157.")

        market = db.scalar(select(Marketplace).where(Marketplace.slug == "strapcode"))
        if market is None:
            market = Marketplace(name="Strapcode", slug="strapcode", base_url="https://www.strapcode.com", active=True)
            db.add(market); db.flush()
        external = db.scalar(select(ExternalProduct).where(
            ExternalProduct.marketplace_id == market.id,
            ExternalProduct.external_product_id == "SS221820B157",
        ))
        if external is None:
            db.add(ExternalProduct(
                marketplace=market, external_product_id="SS221820B157", raw_title=part.name,
                raw_brand="MiLTAT", raw_model="Rollball",
                raw_specs={"manufacturer_part_number": "SS221820B157", "width_mm": 22},
                raw_product_url=STRAPCODE_PRODUCT_URL, mapped_part=part,
                mapping_confidence=Decimal("1.0000"), mapping_status=MappingStatus.MAPPED,
                fetched_at=datetime.now(UTC),
            ))
        offer = db.scalar(select(MarketplaceOffer).where(
            MarketplaceOffer.marketplace_id == market.id,
            MarketplaceOffer.external_product_id == "SS221820B157",
        ))
        if offer is None:
            db.add(MarketplaceOffer(
                part=part, marketplace=market, external_product_id="SS221820B157",
                seller_name="Strapcode", title=part.name, price=None, currency="USD",
                product_url=STRAPCODE_PRODUCT_URL, stock_status=StockStatus.UNKNOWN,
                source_type=OfferSourceType.MANUAL, is_sample=False,
                lifecycle_status=OfferLifecycleStatus.ACTIVE, last_checked_at=datetime.now(UTC),
            ))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
