"""Business logic shared by the routes and the seed script."""

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .estimates import delivery_charge_pkr, distance_km, estimate_delivery
from .models import Hub, Parcel, ScanEvent, utcnow
from .statuses import IN_TRANSIT_STATUSES, STATUS_LABELS, TERMINAL_STATUSES, can_transition
from .tracking import generate_tracking_code, is_valid_code, normalise_code


class ParcelError(Exception):
    """Base class for errors the API turns into a clear response."""


class InvalidTrackingCode(ParcelError):
    pass


class ParcelNotFound(ParcelError):
    pass


class HubNotFound(ParcelError):
    pass


class InvalidTransition(ParcelError):
    pass


def hub_by_code(db: Session, code: str) -> Hub | None:
    return db.scalar(select(Hub).where(func.upper(Hub.code) == code.strip().upper()))


def require_hub(db: Session, code: str) -> Hub:
    hub = hub_by_code(db, code)
    if hub is None:
        raise HubNotFound(f"unknown hub code: {code}")
    return hub


def is_delayed(parcel: Parcel, now: datetime | None = None) -> bool:
    """Past its estimate and still not delivered or returned."""
    if parcel.status in TERMINAL_STATUSES or parcel.estimated_delivery_at is None:
        return False
    return (now or utcnow()) > parcel.estimated_delivery_at


def unique_tracking_code(db: Session) -> str:
    for _ in range(100):
        code = generate_tracking_code()
        exists = db.scalar(select(Parcel.id).where(Parcel.tracking_code == code))
        if exists is None:
            return code
    raise ParcelError("could not generate a unique tracking code")


def create_parcel(db: Session, data, now: datetime | None = None) -> Parcel:
    """Book a parcel, price it, estimate delivery and log the first scan."""
    booked_at = now or utcnow()
    origin = require_hub(db, data.origin_hub_code)
    destination = require_hub(db, data.destination_hub_code)
    distance = distance_km(origin.city, destination.city)
    parcel = Parcel(
        tracking_code=unique_tracking_code(db),
        sender_name=data.sender_name,
        sender_phone=data.sender_phone,
        receiver_name=data.receiver_name,
        receiver_phone=data.receiver_phone,
        receiver_address=data.receiver_address,
        description=data.description,
        origin_hub_id=origin.id,
        destination_hub_id=destination.id,
        current_hub_id=origin.id,
        weight_kg=data.weight_kg,
        service_level=data.service_level,
        status="created",
        delivery_charge_pkr=delivery_charge_pkr(
            data.weight_kg, distance, data.service_level
        ),
        estimated_delivery_at=estimate_delivery(
            booked_at, origin.city, destination.city, data.service_level
        ),
        created_at=booked_at,
        updated_at=booked_at,
    )
    db.add(parcel)
    db.flush()
    db.add(
        ScanEvent(
            parcel_id=parcel.id,
            hub_id=origin.id,
            status="created",
            note=f"Booked at {origin.city} hub",
            occurred_at=booked_at,
        )
    )
    db.commit()
    db.refresh(parcel)
    return parcel


def find_parcel(db: Session, raw_code: str) -> Parcel:
    """Look a parcel up by code, rejecting bad check digits first."""
    code = normalise_code(raw_code)
    if not is_valid_code(code):
        raise InvalidTrackingCode(
            "that tracking code does not look right - please check it and try again"
        )
    parcel = db.scalar(select(Parcel).where(Parcel.tracking_code == code))
    if parcel is None:
        raise ParcelNotFound(f"no parcel found for tracking code {code}")
    return parcel


def add_event(
    db: Session,
    parcel: Parcel,
    status: str,
    hub_code: str | None = None,
    note: str = "",
    now: datetime | None = None,
) -> ScanEvent:
    """Record a scan, enforcing the allowed status transitions."""
    if not can_transition(parcel.status, status):
        raise InvalidTransition(
            f"a parcel that is '{parcel.status}' cannot move to '{status}'"
        )
    hub = require_hub(db, hub_code) if hub_code else parcel.current_hub
    happened_at = now or utcnow()
    event = ScanEvent(
        parcel_id=parcel.id,
        hub_id=hub.id if hub else None,
        status=status,
        note=note,
        occurred_at=happened_at,
    )
    parcel.status = status
    if hub is not None:
        parcel.current_hub_id = hub.id
    parcel.updated_at = happened_at
    if status == "delivered":
        parcel.delivered_at = happened_at
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def search_parcels(
    db: Session,
    *,
    status: str | None = None,
    hub_code: str | None = None,
    service_level: str | None = None,
    delayed: bool | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
    now: datetime | None = None,
) -> list[Parcel]:
    """Filtered parcel list, newest first."""
    stmt = select(Parcel).order_by(Parcel.created_at.desc(), Parcel.id.desc())
    if status:
        stmt = stmt.where(Parcel.status == status)
    if service_level:
        stmt = stmt.where(Parcel.service_level == service_level)
    if hub_code:
        hub = hub_by_code(db, hub_code)
        stmt = stmt.where(Parcel.current_hub_id == (hub.id if hub else -1))
    if query:
        like = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Parcel.tracking_code.ilike(like),
                Parcel.sender_name.ilike(like),
                Parcel.receiver_name.ilike(like),
                Parcel.description.ilike(like),
            )
        )
    parcels = list(db.scalars(stmt).all())
    if delayed is not None:
        parcels = [p for p in parcels if is_delayed(p, now) is delayed]
    return parcels[offset : offset + limit]


def headline_stats(db: Session, now: datetime | None = None) -> dict:
    """Counts over every parcel - the same scope the root page shows."""
    parcels = list(db.scalars(select(Parcel)).all())
    by_status: dict[str, int] = {}
    for parcel in parcels:
        by_status[parcel.status] = by_status.get(parcel.status, 0) + 1
    return {
        "total": len(parcels),
        "in_transit": sum(1 for p in parcels if p.status in IN_TRANSIT_STATUSES),
        "out_for_delivery": by_status.get("out_for_delivery", 0),
        "delivered": by_status.get("delivered", 0),
        "delayed": sum(1 for p in parcels if is_delayed(p, now)),
        "by_status": by_status,
        "hubs": db.scalar(select(func.count()).select_from(Hub)) or 0,
    }


def parcel_to_dict(parcel: Parcel, now: datetime | None = None,
                   include_events: bool = True) -> dict:
    """Plain dict matching ParcelOut, with labels and the delayed flag."""
    data = {
        "tracking_code": parcel.tracking_code,
        "sender_name": parcel.sender_name,
        "receiver_name": parcel.receiver_name,
        "description": parcel.description,
        "origin_hub_code": parcel.origin_hub.code,
        "origin_city": parcel.origin_hub.city,
        "destination_hub_code": parcel.destination_hub.code,
        "destination_city": parcel.destination_hub.city,
        "current_hub_code": parcel.current_hub.code if parcel.current_hub else None,
        "current_city": parcel.current_hub.city if parcel.current_hub else None,
        "weight_kg": parcel.weight_kg,
        "service_level": parcel.service_level,
        "status": parcel.status,
        "status_label": STATUS_LABELS.get(parcel.status, parcel.status),
        "delivery_charge_pkr": parcel.delivery_charge_pkr,
        "estimated_delivery_at": parcel.estimated_delivery_at,
        "delivered_at": parcel.delivered_at,
        "is_delayed": is_delayed(parcel, now),
        "created_at": parcel.created_at,
        "events": [],
    }
    if include_events:
        data["events"] = [
            {
                "status": event.status,
                "status_label": STATUS_LABELS.get(event.status, event.status),
                "hub_code": event.hub.code if event.hub else None,
                "hub_city": event.hub.city if event.hub else None,
                "note": event.note,
                "occurred_at": event.occurred_at,
            }
            for event in parcel.events
        ]
    return data
