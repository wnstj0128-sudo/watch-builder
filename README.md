# Watch Builder

Watch Builder is an Android-first Flutter app and FastAPI backend that finds evidence-aware compatible parts and marketplace candidates for a registered watch. Selecting a part category opens AliExpress/eBay keyword search through a durable database cache; the original catalog remains available in a separate tab. Watch images and canonical part images are optional. Credentials are backend-only and absent credentials produce `NOT_CONFIGURED`, never invented listings.

See [Marketplace implementation and operations](docs/marketplace-integration.md) for setup, API contracts, trust rules, cache behavior, and exact provider limitations.

## Architecture

- Mobile: Flutter, Material 3, Riverpod, Dio, GoRouter, SharedPreferences
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic
- Database: PostgreSQL-first models with SQLite fallback
- Marketplace: existing `Part`/`MarketplaceOffer` records plus independently discovered `MarketplaceListing` candidates with nullable `part_id`
- Trust: compatibility status is evidence-driven; a high score alone never creates `VERIFIED`

See [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md), and [compatibility engine](docs/compatibility-engine.md).

## Folder structure

```text
watch_builder/
├── mobile/                 Flutter Android app, feature-first lib/
├── backend/                FastAPI app, tests and Alembic
│   └── app/
│       ├── api/            Public v1 and admin routes
│       ├── compatibility/  Category evaluators and domain guards
│       ├── db/             Session and seed
│       ├── marketplace/    Provider interface and manual adapter
│       ├── models/         SQLAlchemy entities/enums
│       ├── repositories/   Database queries
│       ├── schemas/        Pydantic contracts
│       ├── services/       Catalog and analytics logic
│       └── tests/
├── database/schema/        Schema policy
├── database/seed/          Seed policy
├── docs/
└── scripts/
```

## Requirements

- Flutter 3.44+ and Dart 3.12+
- Android Studio/SDK and an Android emulator
- Python 3.12
- PostgreSQL 15+ for production-like development, or no database installation for SQLite
- Optional Docker Desktop for the included PostgreSQL Compose service

## Environment variables

Copy `.env.example` to `.env`; never commit it. Set `DATABASE_URL`, `ADMIN_API_KEY`, `PUBLIC_BASE_URL`, and allowed CORS origins. No secret or marketplace key belongs in Flutter. The mobile API URL is compiled with `--dart-define`, not displayed in UI.

Flutter separates environments with `APP_ENV` and `API_BASE_URL`. Development has an emulator-only fallback, while staging and production fail at startup unless a non-local HTTPS URL is supplied:

```powershell
flutter build apk --release `
  --dart-define=APP_ENV=production `
  --dart-define=API_BASE_URL=https://api.your-domain.example/api/v1
```

Production therefore never uses `adb reverse`; that command remains a USB development convenience only.

## Production deployment

The production Compose stack is `Flutter → HTTPS/Caddy → FastAPI → PostgreSQL`. Create the external persistent volumes once, provide real secrets and `API_DOMAIN` in a non-committed `.env`, then run the stack:

```powershell
docker volume create watch_builder_postgres_production
docker volume create watch_builder_caddy_data
docker volume create watch_builder_caddy_config
docker compose -f docker-compose.production.yml config
docker compose -f docker-compose.production.yml up -d --build
```

Caddy performs public TLS termination. FastAPI is not published directly, migrations run as a one-shot service, and PostgreSQL has no public host port. `/health` checks the process and `/health/ready` performs a database query without returning connection details.

## Run backend with SQLite

```powershell
cd .\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/docs` or `http://localhost:8000/health`.

## PostgreSQL setup

Copy `.env.example` to `.env`, set a non-default local password and use:

```dotenv
DATABASE_URL=
```

Start PostgreSQL with `docker compose up -d postgres`, then run migration and seed commands from the backend directory. The models use PostgreSQL JSONB automatically.

## Migrations

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
# After an intentional model change:
.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"
```

Always review generated revisions before applying them.

## Seed data

Run `.\.venv\Scripts\python.exe -m app.db.seed`. It is idempotent and adds Seiko SKX007, SKX009, SRPD55, SRPD51 plus SKX007 parts and three sample offers. All specifications/listings/prices are explicitly development-only and unverified; outbound URLs point to `example.com`.

Development sample data is intentionally separate from the reviewed catalog. After applying migrations, import the manually reviewed records with:

```powershell
.\.venv\Scripts\python.exe -m app.db.import_verified_catalog
```

The reviewed import adds normalized aliases, per-field provenance, media-rights records, a licensed SKX007 image, and one canonical MiLTAT part with manufacturer fitment evidence and a manual official-store offer. It is idempotent. Set `APP_ENV=production` to exclude `SAMPLE` watches, parts, and offers from public catalog responses. Media is public only when `rights_status=APPROVED`; `UNKNOWN`, `REVIEW_REQUIRED`, and `RESTRICTED` assets remain visible only to the admin review API.

### Development multi-brand search catalog

The V2 autocomplete fixture is development-only and idempotent:

```powershell
.\.venv\Scripts\python.exe -m app.db.seed_test_watch_catalog
```

It adds a small `SAMPLE`/`PARTIAL` catalog across Casio, Citizen, Orient, Tissot, Omega, Rolex, Hamilton, Longines, Tudor, and TAG Heuer. It exists to exercise generic normalization, prefix ranking, media placeholders, nullable specifications, and Watch Detail rendering. It is never inserted automatically and is blocked when `APP_ENV=production`.

Search responsibilities are split deliberately:

- `GET /api/v1/watches/autocomplete?q=SK`: lightweight canonical watch suggestions for two or more characters.
- `GET /api/v1/watches/search?q=SKX007`: full submitted-search results.
- `GET /api/v1/watches/{watch_id}`: full generic detail after a canonical suggestion is selected.

Flutter applies a 300 ms debounce, cancels superseded Dio requests, and uses a query version so stale responses cannot replace a newer query. Backend ranking is exact reference, exact alias, normalized model, prefix, then a high-threshold fuzzy fallback over an indexed prefix block. Fuzzy matches are autocomplete-only and never confirm a submitted canonical result. Search always terminates in `IDLE`, `SUCCESS`, `EMPTY`, `ERROR`, or `TIMEOUT`; `LOADING` is never a terminal state.

## Data ingestion and marketplace providers

```text
Source
  -> CSV/Admin importer
  -> identifier normalization
  -> alias/part-number deduplication
  -> REVIEW_REQUIRED
  -> admin verification
  -> database/cache
  -> compatibility engine + evidence
  -> Flutter API
```

Automated imports never mark a record verified. AliExpress Affiliate TOP and eBay Browse transports perform official API requests when configured. Amazon Creators and Coupang Partners transports remain unimplemented; the live API reports `NOT_CONFIGURED` when keys are absent and `NOT_IMPLEMENTED` when keys exist without a transport. Manual reviewed offers remain available without external credentials. Coupang Wing seller APIs are not used for consumer search.

Raw production rows are stored in `watch_import_batches` and `watch_import_items`. They pass normalization and duplicate matching, then remain in `REVIEW_REQUIRED` or `MATCHED` until an authenticated administrator explicitly approves or rejects them. Approval creates an `UNVERIFIED` canonical record; verification is a separate review action. The minimal server-rendered dashboard is available at `/admin` behind HTTP Basic authentication, while JSON admin routes require `X-Admin-Key`.

Zero-result watch searches and empty compatible-part views are aggregated into privacy-limited demand queues. Queries are length-limited and obvious email, URL, phone, and control-character input is discarded; no IP or user identifier is stored by these queues.

## Run Flutter and Android Emulator

Start the backend first. Create an Android emulator in Android Studio Device Manager, launch it, then:

```powershell
cd .\mobile
flutter pub get
flutter devices
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

`10.0.2.2` maps the Android emulator to the Windows host. For a physical device, use a reachable LAN HTTPS/HTTP development address and the same `--dart-define`. Debug Android permits local HTTP; release builds do not opt into cleartext traffic.

For a USB-connected Android device, an isolated local development connection can use ADB reverse:

```powershell
adb reverse tcp:8001 tcp:8001
$env:PUBLIC_BASE_URL='http://127.0.0.1:8001'
# Start FastAPI on port 8001 from this same shell so offer redirects use the
# same reversed origin as the catalog API.
flutter run -d <device-id> --dart-define=API_BASE_URL=http://127.0.0.1:8001/api/v1
```

`API_BASE_URL` and backend `PUBLIC_BASE_URL` must describe the same externally
reachable origin. This is only a USB development setup. Production requires a
configured public HTTPS origin and never uses ADB reverse.

If no AVD exists, open Android Studio > Device Manager > Create device, choose a current Pixel hardware profile, install a stable Google APIs system image, finish creation, and launch it before `flutter run`. The equivalent CLI flow is `sdkmanager` for a selected system image followed by `avdmanager create avd`; choose the installed API/ABI rather than copying a machine-specific example. Check the local toolchain with `flutter doctor -v`. Android SDK licenses are accepted interactively with `flutter doctor --android-licenses`; review and accept them yourself because the command records legal acceptance.

## Tests and verification

```powershell
cd .\backend
.\.venv\Scripts\python.exe -m pytest -q

cd ..\mobile
flutter analyze
flutter test
flutter build apk --debug
```

Or run `powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1` from the project root.

Backend tests cover alias/reference normalization, duplicate prevention, media-rights filtering, exact external-product mapping, provider-disabled behavior, evidence, stale offers, compatible-part filtering, and the prohibition on rule-engine `VERIFIED`. Flutter tests cover cached image/fallback rendering, narrow search/part-card layouts, compatibility evidence parsing, localization, and local My Watches persistence.

## Primary API

The mobile flow uses watch search/detail, compatible parts with category filtering, part detail, compatibility detail, offers, and the tracked `/r/{offer_id}` redirect. Full endpoint details are in [docs/api.md](docs/api.md).

## Compatibility engine

Category modules return explainable rule results. `SPEC_MATCH` means dimensions matched the current rule set, not that a human physically fitted the product. Unknown case clearance remains visible as `?`, and seeded data does not claim verified compatibility. See [docs/compatibility-engine.md](docs/compatibility-engine.md).

## Current limitations and next work

- Admin review has minimal HTTP Basic/API-key authentication; production SSO, audit identities, cloud collection sync, seller onboarding, Amazon/Coupang live transports and credentialed live acceptance testing remain future work
- Development seed specifications and prices are not authoritative commercial data and remain excluded in production mode
- Compatible-part filters are category aware: strap material/color, bracelet type, bezel color/style, and Other subcategory. Spring bars are retained as compatibility data under Other rather than a top-level category.
- Analytics is stored in the application database and intentionally avoids unnecessary personal information
- Watch imagery is optional and does not gate publication. Marketplace cards use the provider's product image URL with a fallback and no persistent image disk cache.

The highest-priority next step is supplying authorized AliExpress/eBay credentials, running the one-query smoke check, then expanding reviewed fitment evidence. Watch image collection is outside the core workflow.

Set `POSTGRES_USER` and `POSTGRES_PASSWORD` in `.env` before starting Docker Compose. The API and database ports are bound to loopback. To enable the administration endpoints, configure `ADMIN_API_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in the local environment.
