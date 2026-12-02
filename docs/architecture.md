# Architecture

Watch Builder is a compatibility catalog with marketplace links, not a marketplace product table. Its three independent assets are:

1. Watch and movement specifications.
2. Evidence-aware Watch ↔ Part compatibility records.
3. Part ↔ MarketplaceOffer mappings.

## Runtime flow

```text
Flutter UI
  → Riverpod provider
    → Repository
      → Dio / FastAPI v1
        → Service / Repository
          → SQLAlchemy
            → PostgreSQL (production) or SQLite (development)

Part detail
  → Compatibility record + rule_results
  → Marketplace offers
  → GET /r/{offer_id}
    → anonymous click event
    → affiliate URL or product URL
```

The app uses feature-first presentation folders. Network, persistence, and business state do not live inside UI widgets. Local My Watches persistence is behind `MyWatchesRepository`, allowing a future authenticated cloud repository to replace it.

The backend separates catalog routes, administrator routes, repositories, compatibility evaluators, marketplace provider contracts, and analytics. External API keys belong only in backend environment variables. Release Android builds do not opt into cleartext HTTP; only the debug manifest enables it for the emulator.

## Scaling path

- Add composite indexes based on production query plans and partition high-volume analytics.
- Materialize compatible-part counts or use a cache when relationship volume grows.
- Process marketplace feeds and rule recomputation in workers, not request handlers.
- Preserve source provenance and version rule evaluations when specifications change.
- Add authenticated admin roles before exposing administrator APIs outside a trusted environment.

