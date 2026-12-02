from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.importers.normalization import normalize_brand_name
from app.models.entities import Brand, BrandAlias, ImportBrandJob, Watch
from app.models.enums import BrandDataStatus, BrandType, CatalogJobStatus


ROOT_DIR = Path(__file__).resolve().parents[3]
SCOPE_FILE = ROOT_DIR / "database" / "master" / "watch_brands_scope.txt"
MAPPING_FILE = ROOT_DIR / "database" / "master" / "watch_brand_mappings.json"


@dataclass(frozen=True)
class MasterBrandSyncResult:
    provided_names: int
    canonical_brands: int
    created_brands: int
    reviewed_mappings: int
    review_required: int
    duplicate_scope_names: int


def _slug(value: str) -> str:
    ascii_slug = "-".join(re.findall(r"[a-z0-9]+", value.casefold()))
    if ascii_slug:
        return ascii_slug[:120]
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
    return f"brand-{digest}"


def _has_hangul(value: str) -> bool:
    # Use code-point ranges so this source remains stable on Windows shells
    # regardless of the active console code page.
    return any(
        0xAC00 <= ord(char) <= 0xD7A3 or 0x3131 <= ord(char) <= 0x318E
        for char in value
    )


class MasterBrandService:
    """Synchronize the user-provided brand scope without inventing models.

    A scope record only means Watch Builder intends to support the brand. It
    does not make the brand's catalog verified or publishable.
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def scope_names() -> list[str]:
        return [
            line.strip()
            for line in SCOPE_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]

    @staticmethod
    def mappings() -> list[dict]:
        return json.loads(MAPPING_FILE.read_text(encoding="utf-8"))["brands"]

    def sync(self) -> MasterBrandSyncResult:
        names = self.scope_names()
        mapping_rows = self.mappings()
        mapping_lookup: dict[str, dict] = {}
        for row in mapping_rows:
            forms = {
                row["canonical_name"],
                row.get("english_name"),
                row.get("korean_name"),
                *(row.get("aliases") or []),
            }
            for form in forms:
                if form:
                    mapping_lookup[normalize_brand_name(str(form))] = row

        created = 0
        reviewed = 0
        pending = 0
        duplicates = 0
        canonical_ids: set[int] = set()
        seen_scope: set[str] = set()
        known_aliases = set(
            self.db.execute(
                select(BrandAlias.brand_id, BrandAlias.normalized_alias)
            ).all()
        )
        known_jobs = set(
            self.db.execute(
                select(ImportBrandJob.brand_id, ImportBrandJob.provider_name)
            ).all()
        )
        for provided_name in names:
            normalized_provided = normalize_brand_name(provided_name)
            if normalized_provided in seen_scope:
                duplicates += 1
                continue
            seen_scope.add(normalized_provided)
            mapping = mapping_lookup.get(normalized_provided)
            if mapping:
                canonical = mapping["canonical_name"]
                english = mapping.get("english_name")
                korean = mapping.get("korean_name")
                brand_type = BrandType(mapping.get("brand_type", "UNKNOWN"))
                tier = int(mapping.get("tier", 3))
                forms = [provided_name, canonical, english, korean, *(mapping.get("aliases") or [])]
                reviewed += 1
            else:
                canonical = provided_name
                english = None if _has_hangul(provided_name) else provided_name
                korean = provided_name if _has_hangul(provided_name) else None
                brand_type = BrandType.UNKNOWN
                tier = 3
                forms = [provided_name]
                pending += 1

            normalized_forms = {
                normalize_brand_name(form) for form in forms if form
            }
            brand = self.db.scalar(
                select(Brand)
                .outerjoin(BrandAlias, BrandAlias.brand_id == Brand.id)
                .where(or_(
                    Brand.normalized_name.in_(normalized_forms),
                    BrandAlias.normalized_alias.in_(normalized_forms),
                ))
                .order_by(Brand.id)
                .limit(1)
            )
            if brand is None:
                slug = _slug(canonical)
                collision = self.db.scalar(select(Brand).where(Brand.slug == slug))
                if collision:
                    slug = f"{slug}-{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:8]}"
                brand = Brand(name=canonical, slug=slug, normalized_name=normalize_brand_name(canonical))
                self.db.add(brand)
                self.db.flush()
                created += 1
            brand.name = canonical
            brand.canonical_name = canonical
            brand.english_name = english
            brand.korean_name = korean
            brand.brand_type = brand_type
            brand.master_scope = True
            brand.catalog_tier = tier
            brand.active = True
            watch_count = self.db.scalar(
                select(func.count(Watch.id)).where(Watch.brand_id == brand.id)
            ) or 0
            brand.data_status = (
                BrandDataStatus.CATALOG_STARTED
                if watch_count
                else BrandDataStatus.SCOPE_ONLY
                if mapping
                else BrandDataStatus.REVIEW_REQUIRED
            )
            seen_aliases: set[str] = set()
            for form in forms:
                if not form:
                    continue
                normalized = normalize_brand_name(form)
                if normalized in seen_aliases:
                    continue
                seen_aliases.add(normalized)
                alias_key = (brand.id, normalized)
                if alias_key in known_aliases:
                    continue
                alias = self.db.scalar(select(BrandAlias).where(
                    BrandAlias.brand_id == brand.id,
                    BrandAlias.normalized_alias == normalized,
                ))
                if alias is None:
                    alias = BrandAlias(
                        brand=brand,
                        alias=form,
                        normalized_alias=normalized,
                    )
                    self.db.add(alias)
                    known_aliases.add(alias_key)
                alias.locale = "ko" if _has_hangul(form) else "en"
                alias.review_required = mapping is None
            job_key = (brand.id, "GenericReviewOnlyProvider")
            if job_key not in known_jobs:
                self.db.add(ImportBrandJob(
                    brand=brand,
                    provider_name="GenericReviewOnlyProvider",
                    status=CatalogJobStatus.PENDING,
                    checkpoint={"scope_name": provided_name},
                ))
                known_jobs.add(job_key)
            canonical_ids.add(brand.id)
        self.db.commit()
        return MasterBrandSyncResult(
            provided_names=len(names),
            canonical_brands=len(canonical_ids),
            created_brands=created,
            reviewed_mappings=reviewed,
            review_required=pending,
            duplicate_scope_names=duplicates,
        )
