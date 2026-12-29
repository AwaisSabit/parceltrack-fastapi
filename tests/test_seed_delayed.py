from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.models import Hub, Parcel
from app.seed import seed_database
from app.services import headline_stats, is_delayed


def test_seed_creates_hubs_and_parcels(db):
    result = seed_database(db)
    assert result == {"hubs": 6, "parcels": 15, "created": True}
    assert db.scalar(select(func.count()).select_from(Hub)) == 6


def test_seed_is_idempotent(db):
    seed_database(db)
    second = seed_database(db)
    assert second["created"] is False
    assert db.scalar(select(func.count()).select_from(Parcel)) == 15


def test_seed_covers_every_status(db):
    seed_database(db)
    statuses = set(db.scalars(select(Parcel.status)).all())
    assert statuses == {
        "created", "picked_up", "arrived_at_hub", "departed_hub",
        "out_for_delivery", "delivered", "failed_attempt", "returned",
    }


def test_seeded_headline_numbers(db):
    seed_database(db)
    stats = headline_stats(db)
    assert (stats["total"], stats["in_transit"], stats["out_for_delivery"],
            stats["delivered"], stats["delayed"]) == (15, 6, 2, 3, 3)


def test_delayed_needs_past_estimate_and_open_status(db):
    seed_database(db)
    parcel = db.scalar(select(Parcel).where(Parcel.status == "created"))
    assert not is_delayed(parcel, parcel.estimated_delivery_at - timedelta(hours=1))
    assert is_delayed(parcel, parcel.estimated_delivery_at + timedelta(hours=1))


def test_delivered_parcel_is_never_delayed(db):
    seed_database(db)
    parcel = db.scalar(select(Parcel).where(Parcel.status == "delivered"))
    far_future = datetime(2030, 1, 1)
    assert not is_delayed(parcel, far_future)


def test_returned_parcel_is_never_delayed(db):
    seed_database(db)
    parcel = db.scalar(select(Parcel).where(Parcel.status == "returned"))
    assert not is_delayed(parcel, datetime(2030, 1, 1))
