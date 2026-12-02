import asyncio
import hashlib
import json
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.marketplace.candidates import generate_queries, score_candidate
from app.marketplace.dto import ListingObservation, ProviderStatus, SearchOutcome, aware, deduplicate, purchase_url_allowed, utcnow
from app.marketplace.live import get_live_providers
from app.marketplace.providers import MarketplaceProvider
from app.models.entities import Compatibility, MarketplaceListing, MarketplaceProviderState, MarketplaceSearchCache, Part
from app.models.enums import CompatibilityStatus, EvidenceType, VerificationMethod
from app.services.publication import ACTUAL_VERIFICATION


class MarketplaceSearchService:
    def __init__(self, db, providers: dict[str, MarketplaceProvider] | None = None):
        self.db = db
        self.settings = get_settings()
        self.providers = get_live_providers() if providers is None else providers

    def _cache_key(self, watch, part_type, provider, queries):
        s = self.settings
        context = [watch.id, part_type, provider, queries, s.aliexpress_target_currency,
                   s.aliexpress_target_language, s.aliexpress_ship_to_country, s.ebay_marketplace_id,
                   s.aliexpress_tracking_id, s.ebay_affiliate_campaign_id, s.ebay_affiliate_reference_id]
        return hashlib.sha256(json.dumps(context, ensure_ascii=True).encode()).hexdigest()

    def _prepare(self, watch, part_type, name, queries):
        now = utcnow()
        key = self._cache_key(watch, part_type, name, queries)
        row = self.db.scalar(select(MarketplaceSearchCache).where(MarketplaceSearchCache.cache_key == key))
        if row is None:
            try:
                with self.db.begin_nested():
                    row = MarketplaceSearchCache(cache_key=key, watch_id=watch.id, part_type=part_type,
                        marketplace=name, listing_ids=[], queries=queries, status="REFRESHING",
                        expires_at=now, refresh_until=now)
                    self.db.add(row)
                    self.db.flush()
            except IntegrityError:
                row = self.db.scalar(select(MarketplaceSearchCache).where(MarketplaceSearchCache.cache_key == key))
        if aware(row.expires_at) > now:
            return row, False
        health = self.db.get(MarketplaceProviderState, name)
        if health and health.retry_at and aware(health.retry_at) > now:
            row.status, row.error_code = health.last_status, health.last_error
            return row, False
        # Atomic DB lease also prevents duplicate calls across multiple API workers.
        claimed = self.db.execute(update(MarketplaceSearchCache).where(
            MarketplaceSearchCache.id == row.id, MarketplaceSearchCache.refresh_until <= now,
            MarketplaceSearchCache.expires_at <= now).values(
                refresh_until=now + timedelta(seconds=self.settings.marketplace_provider_budget_seconds + 15))
            .execution_options(synchronize_session=False))
        self.db.commit()
        self.db.refresh(row)
        return row, claimed.rowcount == 1

    async def _fetch(self, provider, queries, watch, part_type):
        items, statuses, errors = [], [], []
        try:
            async with asyncio.timeout(self.settings.marketplace_provider_budget_seconds):
                for query in queries[:self.settings.marketplace_queries_per_search]:
                    outcome = await provider.search_products(query, watch=watch, part_type=part_type, limit=20)
                    items.extend(outcome.items)
                    statuses.append(outcome.status)
                    if outcome.error:
                        errors.append(outcome.error)
                    if outcome.status not in {ProviderStatus.OK, ProviderStatus.PARTIAL}:
                        break
        except TimeoutError:
            statuses.append(ProviderStatus.TEMPORARY_ERROR)
            errors.append("TIMEOUT")
        except Exception:
            # Do not leak third-party exception strings (may contain signed URLs).
            statuses.append(ProviderStatus.TEMPORARY_ERROR)
            errors.append("PROVIDER_FAILURE")
        status = ProviderStatus.OK if statuses and all(x == ProviderStatus.OK for x in statuses) else ProviderStatus.PARTIAL if items else statuses[-1] if statuses else ProviderStatus.TEMPORARY_ERROR
        return SearchOutcome(status=status, items=deduplicate(items), error=errors[-1] if errors else None)

    def _upsert(self, observation):
        stmt = select(MarketplaceListing).where(MarketplaceListing.marketplace == observation.marketplace,
                                              MarketplaceListing.identity_key == observation.identity_key)
        listing = self.db.scalar(stmt)
        if listing is None:
            try:
                with self.db.begin_nested():
                    listing = MarketplaceListing(marketplace=observation.marketplace,
                        external_product_id=observation.external_product_id, identity_key=observation.identity_key,
                        title=observation.title, first_seen_at=observation.last_checked_at,
                        last_checked_at=observation.last_checked_at, availability=observation.availability)
                    self.db.add(listing)
                    self.db.flush()
            except IntegrityError:
                listing = self.db.scalar(stmt)
        # An older concurrent search must not overwrite a newer stock/price observation.
        if aware(listing.last_checked_at) <= aware(observation.last_checked_at):
            for key, value in observation.model_dump(exclude={"purchase_url"}).items():
                setattr(listing, key, value)
            if observation.availability == "AVAILABLE":
                listing.last_seen_available_at = observation.last_checked_at
        self.db.flush()
        return listing.id

    def _finish(self, cache, outcome):
        now = utcnow()
        ids = [self._upsert(item) for item in outcome.items]
        if outcome.status == ProviderStatus.OK:
            # Missing from a search is NOT proof of a delisted product.
            cache.listing_ids, cache.fetched_at = ids, now
            cache.expires_at = now + timedelta(hours=self.settings.marketplace_cache_hours)
        else:
            if ids:
                cache.listing_ids = list(dict.fromkeys(ids + cache.listing_ids))
            cache.expires_at = now + timedelta(seconds=self.settings.marketplace_retry_seconds)
        cache.status, cache.error_code, cache.refresh_until = outcome.status.value, outcome.error, now
        state = self.db.get(MarketplaceProviderState, cache.marketplace)
        if state is None:
            try:
                with self.db.begin_nested():
                    state = MarketplaceProviderState(marketplace=cache.marketplace)
                    self.db.add(state)
                    self.db.flush()
            except IntegrityError:
                state = self.db.get(MarketplaceProviderState, cache.marketplace)
        if outcome.status == ProviderStatus.OK or ids:
            state.last_success_at = now
        state.last_error, state.last_status = outcome.error, outcome.status.value
        state.retry_at = None if outcome.status == ProviderStatus.OK else now + timedelta(seconds=self.settings.marketplace_retry_seconds)
        self.db.commit()

    def _result(self, watch, part_type, listing):
        if listing.availability == "UNAVAILABLE" or not purchase_url_allowed(listing.affiliate_url or listing.product_url, listing.marketplace):
            return None
        age = utcnow() - aware(listing.last_checked_at)
        if age > timedelta(days=self.settings.marketplace_stale_days):
            return None
        candidate = score_candidate(watch, listing.title, part_type)
        if candidate["compatibility_status"] == "INCOMPATIBLE" or candidate["extracted"]["part_type"] is None:
            return None
        if listing.part_id:
            part = self.db.get(Part, listing.part_id)
            existing = self.db.scalar(select(Compatibility).where(Compatibility.watch_id == watch.id,
                                                                  Compatibility.part_id == listing.part_id))
            if existing and existing.compatibility_status == CompatibilityStatus.INCOMPATIBLE:
                return None
            if (existing and existing.compatibility_status == CompatibilityStatus.VERIFIED
                and existing.verification_method in {VerificationMethod.MANUFACTURER, VerificationMethod.MANUAL_REVIEW}
                and existing.verified_at and existing.evidence_source
                and part.verification_status in ACTUAL_VERIFICATION
                and part.category.value == candidate["extracted"]["part_type"]
                and any(e.verified_at and e.source_url and e.evidence_type in {
                    EvidenceType.MANUFACTURER_COMPATIBILITY, EvidenceType.MANUAL_TEST, EvidenceType.TRUSTED_REVIEW
                } for e in existing.evidence)):
                candidate.update(compatibility_status="CONFIRMED", compatibility_score=existing.compatibility_score / 100)
                candidate["reasons"].append("REVIEWED_CANONICAL_PART_EVIDENCE")
        observation = ListingObservation.model_validate(listing, from_attributes=True)
        return {**observation.model_dump(mode="json"), **candidate, "listing_id": listing.id,
                "part_id": listing.part_id, "freshness": "STALE" if age > timedelta(hours=self.settings.marketplace_cache_hours) else "ACTIVE",
                "purchase_url_type": "AFFILIATE" if listing.affiliate_url else "DIRECT"}

    async def search(self, watch, part_type, *, marketplaces=None, sort="RECOMMENDED", limit=20,
                     material=None, color=None, compatibility_status=None, min_price=None, max_price=None, currency=None):
        queries = generate_queries(watch, part_type)
        selected = marketplaces or list(self.providers)
        caches, jobs, names, statuses, details = {}, [], [], {}, {}
        for name in selected:
            provider = self.providers[name]
            if not provider.configured or provider.implementation != "IMPLEMENTED":
                statuses[name.lower()] = "NOT_CONFIGURED" if not provider.configured else "NOT_IMPLEMENTED"
                continue
            cache, claimed = self._prepare(watch, part_type, name, queries)
            caches[name] = cache
            if claimed:
                names.append(name)
                jobs.append(self._fetch(provider, queries, watch, part_type))
        outcomes = await asyncio.gather(*jobs)
        for name, outcome in zip(names, outcomes):
            self._finish(caches[name], outcome)
        results = []
        for name, cache in caches.items():
            status = cache.status
            if name not in names and aware(cache.refresh_until) > utcnow() and aware(cache.expires_at) <= utcnow():
                status = "REFRESHING"
            statuses[name.lower()] = status
            details[name.lower()] = {"cache_hit": name not in names, "last_error": cache.error_code,
                "last_success_at": aware(cache.fetched_at).isoformat() if cache.fetched_at else None}
            for listing in self.db.scalars(select(MarketplaceListing).where(MarketplaceListing.id.in_(cache.listing_ids))).all():
                result = self._result(watch, part_type, listing)
                if result:
                    results.append(result)
        results = list({r["listing_id"]: r for r in results}.values())
        def keep(r):
            return (not material or r["extracted"]["material"] in material) and (not color or r["extracted"]["color"] in color) and (not compatibility_status or r["compatibility_status"] in compatibility_status) and (not currency or r["currency"] == currency) and (min_price is None or r["price"] is not None and r["price"] >= min_price) and (max_price is None or r["price"] is not None and r["price"] <= max_price)
        results = [r for r in results if keep(r)]
        if sort in {"PRICE_ASC", "PRICE_DESC"}:
            # Group by currency; do not pretend USD and KRW are comparable amounts.
            results.sort(key=lambda r: (r["currency"] or "~", r["price"] is None, (r["price"] or 0) * (-1 if sort == "PRICE_DESC" else 1), -r["compatibility_score"]))
        else:
            results.sort(key=lambda r: (-r["compatibility_score"], r["freshness"] != "ACTIVE", -aware(datetime_from(r["last_checked_at"])).timestamp()))
        return {"watch": {"id": watch.id, "brand": watch.brand.name, "model": watch.model_name, "reference_number": watch.reference_number},
                "part_type": part_type, "providers": statuses, "provider_details": details, "results": results[:limit],
                "total": len(results), "price_sort_grouped_by_currency": sort.startswith("PRICE") and not currency}

    def health(self):
        rows = []
        for name, provider in self.providers.items():
            state = self.db.get(MarketplaceProviderState, name)
            info = provider.health()
            if state:
                info.update(last_success_at=state.last_success_at, last_error=state.last_error, last_status=state.last_status)
            rows.append(info)
        return rows


def datetime_from(value):
    from datetime import datetime
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
