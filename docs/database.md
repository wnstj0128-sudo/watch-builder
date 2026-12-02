# Database

## Tables

| Table | Purpose |
|---|---|
| `brands` | Watch or part manufacturers |
| `movements` | Reusable caliber specifications |
| `watches` | Watch identity and verification state |
| `watch_specifications` | Nullable dimensional and JSONB watch specifications |
| `parts` | Canonical parts, separate from listings |
| `part_specifications` | Common dimensions plus category-specific JSONB |
| `compatibilities` | Watch ↔ Part status, score, evidence and rule explanations |
| `marketplaces` | Marketplace identity and activation |
| `marketplace_offers` | Seller/listing/price/URL records for a canonical part |
| `analytics_events` | Minimal pseudonymous product events |

`compatibilities` has a unique `(watch_id, part_id)` constraint and a score check from 0 through 100. JSON uses `JSONB` on PostgreSQL and JSON on SQLite. Specification values are nullable because absence must remain unknown rather than becoming a fabricated zero.

## Reliability states

Catalog records use `VERIFIED`, `SAMPLE`, `UNVERIFIED`, or `PLACEHOLDER`. Compatibility uses its own `VERIFIED`, `SPEC_MATCH`, `LIKELY`, `UNVERIFIED`, and `INCOMPATIBLE` states. Marketplace sponsorship is intentionally not part of compatibility.

Seed values are development fixtures. Even familiar SKX dimensions are marked sample/unverified until a traceable source review is added.

