from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compatibility import evaluate_compatibility
from app.compatibility.domain import compatibility_from_engine
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import (
    Brand,
    Marketplace,
    MarketplaceOffer,
    Movement,
    Part,
    PartSpecification,
    Watch,
    WatchAlias,
    WatchSpecification,
)
from app.models.enums import (
    DataCompleteness,
    OfferSourceType,
    PartCategory,
    StockStatus,
    VerificationStatus,
)
from app.importers.normalization import normalize_identifier


def seed_data(db: Session) -> None:
    if db.scalar(select(Brand).where(Brand.slug == "seiko")):
        return

    seiko = Brand(
        name="Seiko",
        normalized_name=normalize_identifier("Seiko"),
        slug="seiko",
        country="Japan",
    )
    sample_parts_brand = Brand(
        name="Sample Parts Lab",
        normalized_name=normalize_identifier("Sample Parts Lab"),
        slug="sample-parts-lab",
        country=None,
    )
    db.add_all([seiko, sample_parts_brand])
    db.flush()
    movement_7s26 = Movement(
        manufacturer="Seiko Instruments",
        caliber="7S26",
        movement_type="Automatic",
        extra_specs={"data_notice": "Sample development record; independently verify before purchase."},
    )
    movement_4r36 = Movement(
        manufacturer="Seiko Instruments",
        caliber="4R36",
        movement_type="Automatic",
        extra_specs={"data_notice": "Sample development record; independently verify before purchase."},
    )
    db.add_all([movement_7s26, movement_4r36]); db.flush()

    watch_rows = [
        ("SKX007", "SKX007", "seiko-skx007", movement_7s26, "Black-dial diver reference used as the MVP sample path."),
        ("SKX009", "SKX009", "seiko-skx009", movement_7s26, "Sample catalog record for architecture testing."),
        ("SRPD55", "SRPD55", "seiko-srpd55", movement_4r36, "Sample catalog record for architecture testing."),
        ("SRPD51", "SRPD51", "seiko-srpd51", movement_4r36, "Sample catalog record for architecture testing."),
    ]
    watches: list[Watch] = []
    for model, reference, slug, movement, description in watch_rows:
        watch = Watch(
            brand=seiko,
            model_name=model,
            reference_number=reference,
            normalized_model_name=normalize_identifier(model),
            normalized_reference=normalize_identifier(reference),
            slug=slug,
            description=f"{description} Specifications are unverified sample data, not purchase advice.",
            image_url=None,
            verification_status=VerificationStatus.SAMPLE,
            data_completeness=DataCompleteness.PARTIAL,
        )
        # Nullable by design. These development fixtures are explicitly marked SAMPLE.
        watch.specification = WatchSpecification(
            case_diameter_mm=Decimal("42.50") if model.startswith("SKX") else Decimal("42.50"),
            case_thickness_mm=Decimal("13.25") if model.startswith("SKX") else Decimal("13.40"),
            lug_width_mm=Decimal("22.00"),
            lug_to_lug_mm=Decimal("46.00"),
            movement=movement,
            crystal_type="Sample / unverified",
            spring_bar_diameter_mm=Decimal("2.50") if model.startswith("SKX") else None,
            water_resistance_m=200 if model.startswith("SKX") else 100,
            extra_specs={
                "data_status": "sample_unverified",
                "source_note": "Development fixture; verify against manufacturer/service documentation.",
            },
        )
        db.add(watch)
        watches.append(watch)
    db.flush()
    for watch in watches:
        aliases = {watch.model_name, watch.reference_number, f"Seiko {watch.model_name}"}
        if watch.model_name == "SKX007":
            aliases.update({"SKX007K1", "SKX-007", "SKX 007"})
        normalized_aliases = {
            normalize_identifier(alias): alias for alias in aliases
        }
        for normalized_alias, alias in normalized_aliases.items():
            db.add(
                WatchAlias(
                    watch=watch,
                    brand_id=watch.brand_id,
                    alias=alias,
                    normalized_alias=normalized_alias,
                    alias_type="SEARCH_ALIAS",
                )
            )
    skx007 = watches[0]

    part_definitions = [
        ("22mm Sample FKM Rubber Strap", "SAMPLE-STRAP-22", PartCategory.STRAP, Decimal("22"), "FKM rubber", "STRAIGHT", Decimal("2.5"), {"case_clearance_verified": None}),
        ("Sample Jubilee-style Bracelet", "SAMPLE-JUB-22", PartCategory.BRACELET, Decimal("22"), "Stainless steel", "CURVED", Decimal("2.5"), {"case_clearance_verified": None}),
        ("Sample Fat Spring Bars 22mm", "SAMPLE-SB-22", PartCategory.SPRING_BAR, Decimal("22"), "Stainless steel", "UNIVERSAL", Decimal("2.5"), {}),
        ("Sample Replacement Bezel", "SAMPLE-BEZEL", PartCategory.BEZEL, None, "Stainless steel", None, None, {}),
        ("Sample Bezel Insert", "SAMPLE-INSERT", PartCategory.BEZEL_INSERT, None, "Aluminum", None, None, {}),
        ("Sample Sapphire Crystal", "SAMPLE-CRYSTAL", PartCategory.CRYSTAL, None, "Sapphire", None, None, {}),
    ]
    parts: list[Part] = []
    for name, number, category, width, material, end_type, spring_diameter, extras in part_definitions:
        part = Part(
            brand=sample_parts_brand,
            name=name,
            part_number=number,
            category=category,
            description="Development-only sample part. Existence, fit and specifications are not seller-verified.",
            verification_status=VerificationStatus.SAMPLE,
        )
        part.specification = PartSpecification(
            width_mm=width,
            spring_bar_diameter_mm=spring_diameter,
            material=material,
            mounting_type="STANDARD" if category in {PartCategory.STRAP, PartCategory.BRACELET} else None,
            end_type=end_type,
            extra_specs={"data_status": "sample_unverified", **extras},
        )
        db.add(part); parts.append(part)
    db.flush()

    for part in parts:
        result = evaluate_compatibility(skx007, part)
        db.add(compatibility_from_engine(skx007.id, part.id, result))

    marketplaces = [
        Marketplace(name="Coupang Sample", slug="coupang-sample", base_url="https://example.com", active=True),
        Marketplace(name="Amazon Sample", slug="amazon-sample", base_url="https://example.com", active=True),
        Marketplace(name="Watch Shop Sample", slug="watch-shop-sample", base_url="https://example.com", active=True),
    ]
    db.add_all(marketplaces); db.flush()
    sample_prices = [Decimal("38900"), Decimal("35200"), Decimal("42000")]
    for marketplace, price in zip(marketplaces, sample_prices, strict=True):
        db.add(
            MarketplaceOffer(
                part=parts[0],
                marketplace=marketplace,
                external_product_id=f"SAMPLE-{marketplace.id}",
                seller_name="Sample seller — not a real listing",
                title="SAMPLE LISTING — 22mm FKM Rubber Strap",
                price=price,
                currency="KRW",
                product_url=f"https://example.com/watch-builder/sample-offer-{marketplace.id}",
                stock_status=StockStatus.UNKNOWN,
                source_type=OfferSourceType.MANUAL,
                is_sample=True,
                last_checked_at=datetime.now(timezone.utc),
            )
        )
    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_data(db)
    print("Seed complete. All catalog/offer records are explicitly marked SAMPLE or UNVERIFIED.")


if __name__ == "__main__":
    main()
