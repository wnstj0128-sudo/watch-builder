from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from urllib.parse import urlsplit
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.admin import router as admin_router
from app.api.v1.catalog import router as catalog_router
from app.api.v1.marketplace import router as marketplace_router
from app.admin.dashboard import router as admin_dashboard_router
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import MarketplaceOffer
from app.models.enums import OfferLifecycleStatus
from app.models.enums import AnalyticsEventType
from app.schemas.common import ApiResponse
from app.services.analytics import DatabaseAnalyticsService


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-Admin-Key"],
)
app.include_router(catalog_router, prefix="/api/v1", tags=["catalog"])
app.include_router(marketplace_router, prefix="/api/v1", tags=["marketplace"])
app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(admin_dashboard_router, prefix="/admin", include_in_schema=False)


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"data": None, "meta": None, "errors": [{"code": f"HTTP_{exc.status_code}", "message": str(exc.detail), "field": None}]},
    )


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or f"wb-{uuid4().hex[:16]}"
    started = perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-ms"] = f"{(perf_counter() - started) * 1000:.2f}"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    errors = []
    for item in exc.errors():
        field = ".".join(str(segment) for segment in item.get("loc", [])[1:]) or None
        errors.append({"code": "VALIDATION_ERROR", "message": item["msg"], "field": field})
    return JSONResponse(status_code=422, content={"data": None, "meta": None, "errors": errors})


@app.get("/health", response_model=ApiResponse[dict[str, str]])
def health():
    return ApiResponse(data={"status": "ok"})


@app.get("/health/ready", response_model=ApiResponse[dict[str, str]])
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Database is not ready") from exc
    return ApiResponse(data={"status": "ready", "database": "ok"})


@app.get("/r/{offer_id}", include_in_schema=True)
def redirect_offer(offer_id: int, db: Session = Depends(get_db)):
    offer = db.get(MarketplaceOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    if offer.lifecycle_status in (OfferLifecycleStatus.ENDED, OfferLifecycleStatus.BROKEN):
        raise HTTPException(410, "Offer is no longer available")
    target = offer.affiliate_url or offer.product_url
    parsed = urlsplit(str(target))
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        offer.lifecycle_status = OfferLifecycleStatus.BROKEN
        db.commit()
        raise HTTPException(410, "Offer URL is invalid")
    DatabaseAnalyticsService(db).track(AnalyticsEventType.OFFER_CLICK, offer_id=offer.id, part_id=offer.part_id)
    return RedirectResponse(str(target), status_code=307)
