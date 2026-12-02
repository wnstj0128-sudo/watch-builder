# Marketplace integration — 2026-09-09

## Existing architecture and preserved behavior

Flutter uses Riverpod, Dio, GoRouter, `url_launcher`, and `CatalogImage`. FastAPI uses SQLAlchemy/Alembic. The local database is MySQL; production Compose still uses PostgreSQL. Existing `Part`, `Compatibility`, evidence, `MarketplaceOffer`, tracked `/r/{offer_id}`, category filters, local collections, and localization are preserved. Manual imports still use the legacy `ProviderProduct` DTO. The live `MarketplaceProvider` protocol returns a `SearchOutcome` with status and normalized observations.

No existing catalog rows were deleted or reseeded. The MySQL migration preserved 616 watches, 24 parts, 21 offers, 53 compatibility rows, and 47 evidence rows. No synthetic listings were added to the runtime database. Test fixtures exist only in isolated test databases/transports.

## Provider implementation and authoritative references

| Provider | Transport implementation | Current local credentials | Current search status |
|---|---|---|---|
| AliExpress | IMPLEMENTED — Affiliate TOP keyword search | Absent | NOT_CONFIGURED |
| eBay | IMPLEMENTED — OAuth application token + Browse search | Absent | NOT_CONFIGURED |
| Amazon | NOT_IMPLEMENTED — explicit pending adapter | Absent | NOT_CONFIGURED |
| Coupang | NOT_IMPLEMENTED — explicit Partners-only pending adapter | Absent | NOT_CONFIGURED |

AliExpress uses `aliexpress.affiliate.product.query`, HTTPS `https://eco.taobao.com/router/rest`, TOP `sign_method=hmac` (HMAC-MD5 over ASCII-sorted concatenated parameter names/values), GMT+8 timestamp, and `v=2.0`. This is the documented TOP protocol; it must not be mixed with the separate `/rest` Open Platform SHA256 signing protocol. Product/promotion URLs come exclusively from response fields. Tracking ID is optional in the official method; a returned promotion URL always takes priority. A TOP Affiliate-authorized application is required; seller/Dropship credentials are not interchangeable.

Sources: [official Affiliate query parameters and response](https://developer.alibaba.com/docs/api.htm?apiId=45803), [official TOP signing description](https://open.alitrip.com/docs/doc.htm?articleId=122468&docType=1&source=search&treeId=846), [official HTTPS gateway](https://developer.alibaba.com/docs/doc.htm?articleId=108&docType=1&treeId=1).

eBay uses production `POST /identity/v1/oauth2/token`, HTTP Basic app credentials, `grant_type=client_credentials`, and scope `https://api.ebay.com/oauth/api_scope`. The application token is held in backend memory and refreshed 60 seconds before expiry; concurrent token creation is guarded. A rejected token is refreshed once. Search uses `GET /buy/browse/v1/item_summary/search` and fixed-price listings. Optional `X-EBAY-C-ENDUSERCTX` campaign information requests the official `itemAffiliateWebUrl`.

Sources: [official OAuth authorization guide](https://developer.ebay.com/develop/guides/sell/authorization), [official Browse search](https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search), [official affiliate request headers](https://developer.ebay.com/api-docs/buy/api-browse.html).

Seller feedback counts are not product reviews, AliExpress `evaluate_rate` is not a star rating, and sales volume is not review count. Those DTO fields remain null. Missing stock quantities remain `UNKNOWN`; returned search results are recent observations, not inventory guarantees. Explicit out-of-stock or ended eBay observations become `UNAVAILABLE`.

No real external search was possible in this environment because all four credentials were absent. Auth/signature/response paths were tested with isolated HTTP transports. `IMPLEMENTED` describes transport code, not verified account access.

## Environment variables

Set only in the backend `.env` or deployment environment; restart the backend after changes. Do not place them in Flutter `--dart-define`.

```dotenv
ALIEXPRESS_APP_KEY=""
ALIEXPRESS_APP_SECRET=""
ALIEXPRESS_TRACKING_ID=""
ALIEXPRESS_TARGET_CURRENCY=USD
ALIEXPRESS_TARGET_LANGUAGE=EN
ALIEXPRESS_SHIP_TO_COUNTRY=KR
EBAY_CLIENT_ID=""
EBAY_CLIENT_SECRET=""
# eBay marketplace region
EBAY_MARKETPLACE_ID=EBAY_US
EBAY_AFFILIATE_CAMPAIGN_ID=""
EBAY_AFFILIATE_REFERENCE_ID=""
AMAZON_CREATORS_CLIENT_ID=""
AMAZON_CREATORS_CLIENT_SECRET=""
AMAZON_PARTNER_TAG=""
COUPANG_PARTNERS_ACCESS_KEY=""
COUPANG_PARTNERS_SECRET_KEY=""
MARKETPLACE_CACHE_HOURS=6
MARKETPLACE_STALE_DAYS=7
MARKETPLACE_TIMEOUT_SECONDS=8
MARKETPLACE_PROVIDER_BUDGET_SECONDS=10
MARKETPLACE_QUERIES_PER_SEARCH=3
MARKETPLACE_RETRY_SECONDS=300
```

Amazon/Coupang variables only determine configuration status; supplying them does not implement the transport. No Wing API or scraping fallback exists. Compose passes `.env` into the API container and explicitly keeps `DATABASE_BACKEND=database_url` for the Compose PostgreSQL service. `.env`/environment variants are ignored by Git; `.env.example` remains shareable.

One-query verification (from `backend`):

```powershell
.\.venv\Scripts\python.exe scripts/check_marketplace.py --provider ALIEXPRESS --query "Seiko SKX007 bezel"
.\.venv\Scripts\python.exe scripts/check_marketplace.py --provider EBAY --query "Seiko SKX007 bezel"
```

The script issues one keyword search per selected configured provider, never seeds data, and prints only status, public product summaries and URL/image-presence booleans. Credentials and upstream error bodies are never printed.

## API and Flutter path

`GET /api/v1/watches/{watch_id}/marketplace?part_type=BEZEL`

The existing `ApiResponse` envelope is preserved: `data` contains `watch`, `part_type`, `providers`, `provider_details`, `results`, `total`, and `price_sort_grouped_by_currency`.

Filters: repeated `marketplace`, `material`, `color`, `compatibility_status`; `currency`, `min_price`, `max_price`; `limit` 1–100. Part types: STRAP, BRACELET, BEZEL, BEZEL_INSERT, CRYSTAL, SPRING_BAR, CASEBACK, CROWN, OTHER. Sorts: RECOMMENDED, PRICE_ASC, PRICE_DESC, COMPATIBILITY. Numeric price ranges require a currency. Without a selected currency, price sorting groups by currency instead of inventing exchange rates.

Each result has listing ID, provider/product identity, image/title/price/currency/original price/seller/URLs/availability/shipping/rating/review count/check time, optional canonical part ID, compatibility status/score/reasons/rules/extracted title facts, freshness, and purchase URL type.

Category routes open `PartResultsScreen` with Marketplace first and the preserved catalog screen in a second tab. Riverpod calls the integrated endpoint, cancels obsolete requests and renders the normalized result. Filters use the same database search cache. A watch with zero registered parts can still search candidates. Missing watch imagery is not a search, detail, or publication blocker. Product cards use listing image URLs through the existing fallback component, with persistent disk caching disabled for these provider images.

## Purchase links and analytics

`purchase_url = affiliate_url or product_url`, preserving the exact provider-returned URL. No product URLs are constructed from IDs. Server purchase domains are provider-allowlisted.

Flutter posts to `POST /api/v1/marketplace/listings/{listing_id}/click` with `watch_id` and `part_type`. The server rechecks availability/fitment and records listing, watch, marketplace, type, time, and AFFILIATE/DIRECT. It returns the current resolved purchase URL. Flutter opens it using `LaunchMode.externalApplication` and handles launcher failure without crashing. An explicit 4xx rejection prevents opening; a network/5xx tracking failure falls back to the already received purchase URL. Existing `/r/{offer_id}` tracking remains intact.

## Database and migration

Migration `a260909_marketplace`, parent `f5a7b9c1d234`, adds only:

| Table | Contents and indexes |
|---|---|
| `marketplace_listings` | provider, nullable external ID, identity hash, nullable Part FK, title, image/product/affiliate URLs, nullable price/currency/original price/seller/shipping/rating/reviews, availability, first/check/last-available timestamps, created/updated timestamps. Unique provider+external ID and provider+identity hash; Part and provider/check-time indexes. |
| `marketplace_search_cache` | hashed query context, watch/type/provider, listing IDs and queries as JSON, status/error, fetched/expiry/refresh-lease times. Unique cache key; watch/type/provider index. |
| `marketplace_provider_state` | provider primary key, last success/error/status and retry time. No tokens or secrets. |
| `marketplace_listing_clicks` | watch/listing FKs, provider/type, AFFILIATE/DIRECT, indexed click timestamp. No IP or user identifier. |

An authenticated `PATCH /api/v1/admin/marketplace-listings/{listing_id}/part` accepts `{"part_id":123}` or null. This only connects identity; it does not create or promote compatibility evidence.

Existing `watchbase_brands` and `watchbase_crawl_pages` belong to a separate crawler in the shared DB. They are explicitly excluded from Alembic autogeneration so they cannot be proposed for deletion. Other tables/columns remain subject to normal drift checks. Actual MySQL upgrade/current/check were verified. Isolated SQLite tests verify this migration's upgrade, downgrade, four-table schema, and preservation of prior catalog rows. Pre-existing SQLite enum/constraint differences in older migrations are not changed by this feature.

## Cache, availability and failure handling

- Default search TTL: 6 hours, configurable 1–24. Cache includes empty successful results.
- Queries are generated from canonical reference, real aliases, brand/model/family and category-specific measurements. Default 3 distinct queries per provider/search. Providers run concurrently; a provider's requests are sequential and share a 10-second total budget, with 8-second HTTP timeouts.
- A DB refresh lease prevents duplicate concurrent calls for the same watch/type/provider context, including across API workers.
- Transient/auth/quota failures retain safe previous results and impose a 5-minute retry backoff, also recorded at provider level. A failed provider does not discard another provider's results. Received results survive a later query timeout as PARTIAL.
- Deduplication uses provider+external ID, then normalized direct URL, then title/seller/price/currency identity. New observations update the listing row without creating a Part.
- Listings older than TTL are visibly STALE. Cached failure fallback is limited to 7 days; older observations are hidden. No result missing from a keyword search is automatically declared ended. Explicit UNAVAILABLE observations stay in DB but are hidden from user search.
- Legacy `MarketplaceOffer` API now includes freshness and its UI no longer presents stale inventory as currently in stock. Legacy manual offers are not silently relabelled as freshly fetched API listings.
- Refresh is on demand after expiry, not a background inventory polling job. eBay token caching is per API process; search caching and retry state are database-backed.

## Compatibility trust

Title parsing extracts explicit references, part type, brand, unambiguous width, explicitly labelled diameter/thickness, material/color/shape/attachment/end type. Ambiguous variants remain unknown. Existing category evaluators are reused and additional missing fitment guards are exposed.

- STRAP: matching width may be PROBABLE; attachment still requires checking. Proprietary attachment without a matching reference is UNKNOWN.
- BRACELET: width alone is UNKNOWN. Case family, endlink geometry and springbar position remain required.
- BEZEL: family, mounting and dimensions remain required.
- CRYSTAL: diameter, thickness, shape and gasket remain required; known shape/dimension conflicts are rejected.
- A seller's exact watch reference can be PROBABLE but cannot produce CONFIRMED.
- CONFIRMED requires an explicitly linked reviewed canonical Part, existing VERIFIED compatibility, manufacturer/manual verification method, verification date/source, and dated manufacturer/manual-fit/trusted-review evidence.
- Wrong category, explicit exclusion, known dimensional conflict and unavailable listings are filtered out. A product title alone is never written as canonical VERIFIED compatibility.

## Remaining release work

1. Supply Affiliate TOP/eBay production credentials and run live acceptance on real listings, product images and browser/app purchase destinations. Current environment has none.
2. Confirm per-account quotas, image-display rules and market/country access with the providers. Persistent provider-image caching is disabled by default.
3. Expand reviewed Part mappings and category-specific real fitment evidence; seller titles remain claims.
4. Implement authorized Amazon Creators/Coupang Partners transports only after usable account access exists.
5. Align MySQL versus production PostgreSQL deployment policy, production identity/authentication and Android release signing. The pre-existing production guard still requires PostgreSQL.
6. At larger scale, add a shared token store, cache retention jobs and scheduled stock/detail refresh with explicit provider quotas. Current refresh is request-driven.
