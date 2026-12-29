"""ParcelTrack API: public tracking plus staff booking and scanning."""

import csv
import io
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import require_api_key
from .database import get_db, init_db
from .models import Hub
from .schemas import EventIn, HubIn, HubOut, ParcelIn, ParcelOut
from .services import (
    HubNotFound,
    InvalidTrackingCode,
    InvalidTransition,
    ParcelNotFound,
    add_event,
    create_parcel,
    find_parcel,
    headline_stats,
    parcel_to_dict,
    search_parcels,
)

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="12" fill="#0f766e"/>'
    '<path d="M14 24 32 14l18 10v20L32 54 14 44z" fill="#f59e0b"/>'
    '<path d="M14 24l18 10 18-10M32 34v20" stroke="#78350f" stroke-width="3" fill="none"/>'
    "</svg>"
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ParcelTrack",
    description="Generic parcel tracking API with public tracking by code.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "parceltrack"}


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(content=FAVICON_SVG, media_type="image/svg+xml")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root(db: Session = Depends(get_db)) -> str:
    stats = headline_stats(db)
    cards = [
        ("Total parcels", stats["total"]),
        ("In transit", stats["in_transit"]),
        ("Out for delivery", stats["out_for_delivery"]),
        ("Delivered", stats["delivered"]),
        ("Delayed", stats["delayed"]),
    ]
    card_html = "".join(
        f'<div class="card"><span>{value}</span><small>{label}</small></div>'
        for label, value in cards
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>ParcelTrack</title><link rel="icon" href="/favicon.ico">
<style>
body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:760px;padding:0 1rem;color:#134e4a}}
.cards{{display:flex;flex-wrap:wrap;gap:.75rem}}
.card{{background:#f0fdfa;border:1px solid #99f6e4;border-radius:12px;padding:1rem 1.25rem;min-width:120px}}
.card span{{display:block;font-size:1.8rem;font-weight:700}}
a{{color:#0f766e}}
</style></head><body>
<h1>ParcelTrack</h1>
<p>A generic parcel tracking API. Customers track a parcel with its code;
staff book parcels and record scans with an API key.</p>
<div class="cards">{card_html}</div>
<p>{stats["hubs"]} hubs in the network. Counts above cover every parcel
currently in the system; delayed means past the delivery estimate and not
yet delivered or returned.</p>
<p>Try the <a href="/docs">API documentation</a> or track a parcel at
<code>/api/track/PT-XXXXXXXX-C</code>.</p>
</body></html>"""


def _hub_out(hub: Hub) -> dict:
    return {
        "id": hub.id,
        "code": hub.code,
        "name": hub.name,
        "city": hub.city,
        "address": hub.address,
    }


@app.get("/api/hubs", response_model=list[HubOut], tags=["hubs"])
def list_hubs(db: Session = Depends(get_db)) -> list[dict]:
    hubs = db.scalars(select(Hub).order_by(Hub.city)).all()
    return [_hub_out(hub) for hub in hubs]


@app.post(
    "/api/hubs",
    response_model=HubOut,
    status_code=201,
    tags=["hubs"],
    dependencies=[Depends(require_api_key)],
)
def create_hub(payload: HubIn, db: Session = Depends(get_db)) -> dict:
    code = payload.code.strip().upper()
    if db.scalar(select(Hub).where(Hub.code == code)) is not None:
        raise HTTPException(status_code=409, detail=f"hub code {code} already exists")
    hub = Hub(code=code, name=payload.name, city=payload.city, address=payload.address)
    db.add(hub)
    db.commit()
    db.refresh(hub)
    return _hub_out(hub)


@app.post(
    "/api/parcels",
    response_model=ParcelOut,
    status_code=201,
    tags=["parcels"],
    dependencies=[Depends(require_api_key)],
)
def book_parcel(payload: ParcelIn, db: Session = Depends(get_db)) -> dict:
    try:
        parcel = create_parcel(db, payload)
    except HubNotFound as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return parcel_to_dict(parcel)


@app.get("/api/parcels", response_model=list[ParcelOut], tags=["parcels"])
def list_parcels(
    status: str | None = None,
    hub_code: str | None = None,
    service_level: str | None = None,
    delayed: bool | None = None,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[dict]:
    parcels = search_parcels(
        db,
        status=status,
        hub_code=hub_code,
        service_level=service_level,
        delayed=delayed,
        query=q,
        limit=limit,
        offset=offset,
    )
    return [parcel_to_dict(parcel, include_events=False) for parcel in parcels]


@app.get("/api/track/{tracking_code}", response_model=ParcelOut, tags=["tracking"])
def track_parcel(tracking_code: str, db: Session = Depends(get_db)) -> dict:
    """Public tracking: no login, the code itself is the key."""
    try:
        parcel = find_parcel(db, tracking_code)
    except InvalidTrackingCode as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ParcelNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return parcel_to_dict(parcel)


@app.post(
    "/api/parcels/{tracking_code}/events",
    response_model=ParcelOut,
    tags=["parcels"],
    dependencies=[Depends(require_api_key)],
)
def record_scan(
    tracking_code: str, payload: EventIn, db: Session = Depends(get_db)
) -> dict:
    try:
        parcel = find_parcel(db, tracking_code)
        add_event(db, parcel, payload.status, payload.hub_code, payload.note)
    except InvalidTrackingCode as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ParcelNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except HubNotFound as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.refresh(parcel)
    return parcel_to_dict(parcel)


@app.get("/api/stats", tags=["parcels"])
def stats(db: Session = Depends(get_db)) -> dict:
    return headline_stats(db)


@app.get("/api/export/parcels.csv", tags=["parcels"])
def export_parcels_csv(db: Session = Depends(get_db)) -> Response:
    parcels = search_parcels(db, limit=1000)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "tracking_code", "sender_name", "receiver_name", "origin_city",
            "destination_city", "current_city", "weight_kg", "service_level",
            "status", "delivery_charge_pkr", "estimated_delivery_at",
            "is_delayed", "created_at",
        ]
    )
    for parcel in parcels:
        data = parcel_to_dict(parcel, include_events=False)
        writer.writerow(
            [
                data["tracking_code"], data["sender_name"], data["receiver_name"],
                data["origin_city"], data["destination_city"],
                data["current_city"] or "", data["weight_kg"],
                data["service_level"], data["status"],
                data["delivery_charge_pkr"],
                data["estimated_delivery_at"].isoformat()
                if data["estimated_delivery_at"] else "",
                str(data["is_delayed"]).lower(),
                data["created_at"].isoformat(),
            ]
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=parcels.csv"},
    )
