# API

Successful JSON endpoints use:

```json
{"data": {}, "meta": null, "errors": []}
```

Paginated endpoints return `page`, `page_size`, `total`, and `total_pages` in `meta`. HTTP and validation failures return `data: null` with structured error items and the correct HTTP status.

## Public catalog

- `GET /health`
- `GET /api/v1/watches`
- `GET /api/v1/watches/search?q=SKX007`
- `GET /api/v1/watches/{watch_id}`
- `GET /api/v1/watches/{watch_id}/compatible-parts?category=STRAP`
- `GET /api/v1/parts/{part_id}`
- `GET /api/v1/parts/{part_id}/compatibility/{watch_id}`
- `GET /api/v1/parts/{part_id}/offers`
- `GET /api/v1/brands`
- `GET /api/v1/marketplaces`
- `GET /r/{offer_id}` — logs `OFFER_CLICK`, then redirects

## Administrator API

Supply `X-Admin-Key` from backend environment configuration. Watch, part, and offer routes are separated under `/api/v1/admin` and include list/create/update/delete operations. This header is an MVP control, not a substitute for production identity, authorization, audit logging, rate limits, and key rotation.

Interactive documentation is available at `/docs` while the API runs.

