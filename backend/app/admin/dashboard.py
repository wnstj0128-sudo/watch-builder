import hashlib
import hmac
import time
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin_basic
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import (
    Compatibility,
    CompatibilityCandidate,
    ImportBatch,
    ImportItem,
    MarketplaceOffer,
    MissingPartDemand,
    MissingWatchDemand,
    Part,
    PartMedia,
    Watch,
    WatchMedia,
)
from app.models.enums import (
    CompatibilityStatus,
    ImportItemStatus,
    OfferLifecycleStatus,
    RightsStatus,
    VerificationStatus,
)
from app.services.data_budget import DataBudgetService
from app.services.import_staging import ImportStagingService


router = APIRouter(dependencies=[Depends(require_admin_basic)])


def _token(action: str, bucket: int | None = None) -> str:
    bucket = bucket if bucket is not None else int(time.time() // 3600)
    digest = hmac.new(
        get_settings().admin_api_key.encode(), f"{bucket}:{action}".encode(), hashlib.sha256
    ).hexdigest()
    return f"{bucket}.{digest}"


def _require_token(action: str, token: str) -> None:
    try:
        bucket = int(token.split(".", 1)[0])
    except (ValueError, IndexError) as exc:
        raise HTTPException(403, "Invalid admin action token") from exc
    current = int(time.time() // 3600)
    if bucket not in (current, current - 1) or not hmac.compare_digest(token, _token(action, bucket)):
        raise HTTPException(403, "Expired admin action token")


def _layout(title: str, content: str) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Watch Builder Admin</title>
<style>
body{{font:15px system-ui;margin:0;background:#f5f3ee;color:#1d2530}}nav{{padding:16px 24px;background:#17212d;color:white}}
nav a{{color:white;margin-right:18px}}main{{max-width:1180px;margin:auto;padding:24px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}}
.card,table{{background:white;border:1px solid #ddd8ce;border-radius:12px}}.card{{padding:18px}}table{{width:100%;border-collapse:collapse;overflow:hidden}}
th,td{{padding:10px;text-align:left;border-bottom:1px solid #eee}}code{{word-break:break-all}}button{{padding:8px 12px;margin:2px;border:0;border-radius:8px;background:#315f91;color:white}}
.reject{{background:#9d3d3d}}.muted{{color:#647080}}h1{{margin-top:0}}</style></head><body>
<nav><strong>Watch Builder Admin</strong> · <a href="/admin">Review</a><a href="/admin/catalog">Catalog</a><a href="/admin/imports">Imports</a><a href="/admin/demand">Demand</a><a href="/admin/offers">Offers</a></nav>
<main><h1>{escape(title)}</h1>{content}</main></body></html>""")


def _count(db: Session, model, *conditions) -> int:
    stmt = select(func.count()).select_from(model)
    if conditions:
        stmt = stmt.where(*conditions)
    return db.scalar(stmt) or 0


@router.get("", response_class=HTMLResponse)
def dashboard(db: Session = Depends(get_db)):
    actual_watches = _count(db, Watch, Watch.verification_status != VerificationStatus.SAMPLE)
    actual_parts = _count(db, Part, Part.verification_status != VerificationStatus.SAMPLE)
    approved_watch_media = _count(db, WatchMedia, WatchMedia.rights_status == RightsStatus.APPROVED)
    approved_part_media = _count(db, PartMedia, PartMedia.rights_status == RightsStatus.APPROVED)
    active_statuses = (
        OfferLifecycleStatus.ACTIVE,
        OfferLifecycleStatus.ACTIVE_VERIFIED,
        OfferLifecycleStatus.ACTIVE_URL_ONLY,
    )
    cards = {
        "Import candidates": _count(db, ImportItem, ImportItem.status.in_((ImportItemStatus.MATCHED, ImportItemStatus.REVIEW_REQUIRED))),
        "Media rights pending": _count(db, WatchMedia, WatchMedia.rights_status == RightsStatus.REVIEW_REQUIRED) + _count(db, PartMedia, PartMedia.rights_status == RightsStatus.REVIEW_REQUIRED),
        "Compatibility pending": _count(db, Compatibility, Compatibility.compatibility_status == CompatibilityStatus.UNVERIFIED) + _count(db, CompatibilityCandidate),
        "Real watches": actual_watches,
        "Approved watch media": approved_watch_media,
        "Real parts": actual_parts,
        "Approved part media": approved_part_media,
        "Active offers": _count(db, MarketplaceOffer, MarketplaceOffer.lifecycle_status.in_(active_statuses), MarketplaceOffer.is_sample.is_(False)),
        "Out of stock": _count(db, MarketplaceOffer, MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.OUT_OF_STOCK),
        "Broken offers": _count(db, MarketplaceOffer, MarketplaceOffer.lifecycle_status == OfferLifecycleStatus.BROKEN),
        "Missing watches": _count(db, MissingWatchDemand),
        "Missing parts": _count(db, MissingPartDemand),
    }
    budget = DataBudgetService().snapshot().as_dict()
    content = '<div class="grid">' + "".join(
        f'<div class="card"><div class="muted">{escape(label)}</div><h2>{value}</h2></div>'
        for label, value in cards.items()
    ) + (
        "</div><h2>Data budget</h2>"
        f"<p>{budget['total_mb']} MB used / {budget['budget_gb']} GB budget · "
        f"{budget['disk_free_gb']} GB disk free</p>"
        "<p class='muted'>Production writes require authentication and explicit review. No import is automatically VERIFIED.</p>"
    )
    return _layout("Review Queue", content)


@router.get("/catalog", response_class=HTMLResponse)
def catalog(db: Session = Depends(get_db)):
    watches = db.scalars(select(Watch).order_by(Watch.id.desc()).limit(200)).all()
    parts = db.scalars(select(Part).order_by(Part.id.desc()).limit(200)).all()
    compatibilities = db.scalars(
        select(Compatibility).order_by(Compatibility.id.desc()).limit(200)
    ).all()
    watch_media = db.scalars(
        select(WatchMedia)
        .where(WatchMedia.rights_status != RightsStatus.APPROVED)
        .order_by(WatchMedia.id.desc())
        .limit(200)
    ).all()
    part_media = db.scalars(
        select(PartMedia)
        .where(PartMedia.rights_status != RightsStatus.APPROVED)
        .order_by(PartMedia.id.desc())
        .limit(200)
    ).all()
    watch_rows = "".join(
        f"<tr><td>{item.id}</td><td>{escape(item.brand.name)}</td>"
        f"<td>{escape(item.model_name)}</td><td>{escape(item.reference_number)}</td>"
        f"<td>{escape(item.verification_status.value)}</td></tr>"
        for item in watches
    ) or "<tr><td colspan=5>No watches</td></tr>"
    part_rows = "".join(
        f"<tr><td>{item.id}</td><td>{escape(item.manufacturer or '')}</td>"
        f"<td>{escape(item.name)}</td><td>{escape(item.category.value)}</td>"
        f"<td>{escape(item.verification_status.value)}</td></tr>"
        for item in parts
    ) or "<tr><td colspan=5>No parts</td></tr>"
    compatibility_rows = "".join(
        f"<tr><td>{item.id}</td><td>{item.watch_id}</td><td>{item.part_id}</td>"
        f"<td>{escape(item.compatibility_status.value)}</td>"
        f"<td>{escape(item.verification_method.value)}</td><td>{len(item.evidence)}</td></tr>"
        for item in compatibilities
    ) or "<tr><td colspan=6>No compatibility records</td></tr>"
    media_rows = "".join(
        f"<tr><td>Watch</td><td>{item.watch_id}</td><td>{escape(item.source_name)}</td>"
        f"<td><code>{escape(item.source_url)}</code></td><td>{escape(item.rights_status.value)}</td></tr>"
        for item in watch_media
    ) + "".join(
        f"<tr><td>Part</td><td>{item.part_id}</td><td>{escape(item.source_name)}</td>"
        f"<td><code>{escape(item.source_url)}</code></td><td>{escape(item.rights_status.value)}</td></tr>"
        for item in part_media
    )
    media_rows = media_rows or "<tr><td colspan=5>No media awaiting rights review</td></tr>"
    return _layout(
        "Catalog Review",
        f"<h2>Watches</h2><table><tr><th>ID</th><th>Brand</th><th>Model</th><th>Reference</th><th>Status</th></tr>{watch_rows}</table>"
        f"<h2>Parts</h2><table><tr><th>ID</th><th>Manufacturer</th><th>Name</th><th>Category</th><th>Status</th></tr>{part_rows}</table>"
        f"<h2>Compatibility and evidence</h2><table><tr><th>ID</th><th>Watch</th><th>Part</th><th>Status</th><th>Method</th><th>Evidence</th></tr>{compatibility_rows}</table>"
        f"<h2>Media rights review</h2><table><tr><th>Type</th><th>Owner</th><th>Source</th><th>URL</th><th>Rights</th></tr>{media_rows}</table>",
    )


@router.get("/imports", response_class=HTMLResponse)
def imports(db: Session = Depends(get_db)):
    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.id.desc()).limit(100)).all()
    items = db.scalars(select(ImportItem).where(
        ImportItem.status.in_((ImportItemStatus.MATCHED, ImportItemStatus.REVIEW_REQUIRED))
    ).order_by(ImportItem.id).limit(200)).all()
    batch_rows = "".join(
        f"<tr><td>{x.id}</td><td>{escape(x.target_type.value)}</td><td>{escape(x.source)}</td><td>{escape(x.status.value)}</td><td>{x.success_count}/{x.row_count}</td></tr>"
        for x in batches
    ) or "<tr><td colspan=5>No batches</td></tr>"
    item_rows = "".join(
        f"<tr><td>{x.id}</td><td><code>{escape(str(x.raw_data))}</code></td><td>{escape(x.status.value)}</td><td>"
        f'<form method="post" style="display:inline" action="/admin/import-items/{x.id}/approve?token={_token(f"approve:{x.id}")}"><button>Approve</button></form>'
        f'<form method="post" style="display:inline" action="/admin/import-items/{x.id}/reject?token={_token(f"reject:{x.id}")}"><button class="reject">Reject</button></form></td></tr>'
        for x in items
    ) or "<tr><td colspan=4>No pending items</td></tr>"
    return _layout("Imports", f"<h2>Batches</h2><table><tr><th>ID</th><th>Target</th><th>Source</th><th>Status</th><th>Approved</th></tr>{batch_rows}</table><h2>Pending review</h2><table><tr><th>ID</th><th>Raw row</th><th>Status</th><th>Action</th></tr>{item_rows}</table>")


@router.post("/import-items/{item_id}/approve")
def approve_import(item_id: int, token: str = Query(), db: Session = Depends(get_db)):
    _require_token(f"approve:{item_id}", token)
    try:
        ImportStagingService(db).approve(item_id, "Approved in web admin")
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return RedirectResponse("/admin/imports", status_code=303)


@router.post("/import-items/{item_id}/reject")
def reject_import(item_id: int, token: str = Query(), db: Session = Depends(get_db)):
    _require_token(f"reject:{item_id}", token)
    try:
        ImportStagingService(db).reject(item_id, "Rejected in web admin")
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return RedirectResponse("/admin/imports", status_code=303)


@router.get("/demand", response_class=HTMLResponse)
def demand(db: Session = Depends(get_db)):
    watches = db.scalars(select(MissingWatchDemand).order_by(MissingWatchDemand.search_count.desc()).limit(100)).all()
    parts = db.scalars(select(MissingPartDemand).order_by(MissingPartDemand.view_count.desc()).limit(100)).all()
    watch_rows = "".join(f"<tr><td>{escape(x.display_query)}</td><td>{x.search_count}</td><td>{x.last_seen_at}</td></tr>" for x in watches) or "<tr><td colspan=3>No demand yet</td></tr>"
    part_rows = "".join(f"<tr><td>{x.watch_id}</td><td>{escape(x.category)}</td><td><code>{escape(x.filter_signature)}</code></td><td>{x.view_count}</td></tr>" for x in parts) or "<tr><td colspan=4>No demand yet</td></tr>"
    return _layout("Missing Demand", f"<h2>Missing watches</h2><table><tr><th>Query</th><th>Count</th><th>Last seen</th></tr>{watch_rows}</table><h2>Missing parts</h2><table><tr><th>Watch</th><th>Category</th><th>Filters</th><th>Count</th></tr>{part_rows}</table>")


@router.get("/offers", response_class=HTMLResponse)
def offers(db: Session = Depends(get_db)):
    items = db.scalars(select(MarketplaceOffer).order_by(MarketplaceOffer.id.desc()).limit(200)).all()
    rows = "".join(
        f"<tr><td>{x.id}</td><td>{escape(x.title)}</td><td>{escape(x.currency)} {x.price if x.price is not None else 'No price'}</td><td>{escape(x.lifecycle_status.value)}</td><td><code>{escape(x.product_url)}</code></td>"
        f'<td><form method="post" action="/admin/offers/{x.id}/broken?token={_token(f"broken:{x.id}")}"><button class="reject">Mark broken</button></form></td></tr>'
        for x in items
    ) or "<tr><td colspan=6>No offers</td></tr>"
    return _layout("Marketplace Offers", f"<table><tr><th>ID</th><th>Offer</th><th>Price</th><th>Status</th><th>URL</th><th>Action</th></tr>{rows}</table>")


@router.post("/offers/{offer_id}/broken")
def mark_offer_broken(offer_id: int, token: str = Query(), db: Session = Depends(get_db)):
    _require_token(f"broken:{offer_id}", token)
    offer = db.get(MarketplaceOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    offer.lifecycle_status = OfferLifecycleStatus.BROKEN
    db.commit()
    return RedirectResponse("/admin/offers", status_code=303)
