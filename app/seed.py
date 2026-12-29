"""Seed generic demo hubs and parcels across every status.

Safe to run more than once: if parcels already exist nothing is added.
Timestamps are relative to "now" so the delayed parcels stay delayed and
the fresh ones stay fresh whenever the seed runs.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .estimates import delivery_charge_pkr, distance_km, estimate_delivery
from .models import Hub, Parcel, ScanEvent, utcnow
from .tracking import code_for_serial

HUBS = [
    ("LHR", "Lahore Central Hub", "Lahore", "Industrial Estate, Kot Lakhpat, Lahore"),
    ("KHI", "Karachi Port Hub", "Karachi", "Korangi Industrial Area, Karachi"),
    ("ISB", "Islamabad Hub", "Islamabad", "I-9 Industrial Area, Islamabad"),
    ("FSD", "Faisalabad Hub", "Faisalabad", "Sargodha Road, Faisalabad"),
    ("MUL", "Multan Hub", "Multan", "Vehari Road, Multan"),
    ("PEW", "Peshawar Hub", "Peshawar", "Hayatabad Industrial Estate, Peshawar"),
]

# sender, receiver, origin, destination, kg, service, description,
# booked hours ago, journey [(status, hub code, hours ago, note), ...]
PARCELS = [
    ("Ahmed Raza", "Fatima Noor", "LHR", "ISB", 1.2, "standard",
     "Box of books", 3,
     [("created", "LHR", 3, "Booked at Lahore hub")]),
    ("Bilal Hussain", "Ayesha Khan", "FSD", "LHR", 0.6, "express",
     "Documents envelope", 5,
     [("created", "FSD", 5, "Booked at Faisalabad hub")]),
    ("Usman Tariq", "Hira Shahid", "LHR", "KHI", 4.5, "standard",
     "Kitchen appliance", 20,
     [("created", "LHR", 20, "Booked at Lahore hub"),
      ("picked_up", "LHR", 18, "Collected from sender")]),
    ("Mariam Aslam", "Ali Hamza", "ISB", "PEW", 0.8, "express",
     "Phone accessories", 8,
     [("created", "ISB", 8, "Booked at Islamabad hub"),
      ("picked_up", "ISB", 7, "Collected from sender")]),
    ("Hassan Javed", "Zainab Tariq", "LHR", "MUL", 2.0, "standard",
     "Clothing parcel", 30,
     [("created", "LHR", 30, "Booked at Lahore hub"),
      ("picked_up", "LHR", 28, "Collected from sender"),
      ("arrived_at_hub", "MUL", 6, "Arrived at Multan hub")]),
    ("Kamran Iqbal", "Sana Mehmood", "KHI", "ISB", 6.0, "standard",
     "Computer parts", 192,
     [("created", "KHI", 192, "Booked at Karachi hub"),
      ("picked_up", "KHI", 190, "Collected from sender"),
      ("departed_hub", "KHI", 180, "Departed Karachi hub"),
      ("arrived_at_hub", "LHR", 120, "Arrived at Lahore hub, awaiting onward truck")]),
    ("Nadia Farooq", "Omar Sheikh", "LHR", "KHI", 3.1, "standard",
     "Gift hamper", 40,
     [("created", "LHR", 40, "Booked at Lahore hub"),
      ("picked_up", "LHR", 38, "Collected from sender"),
      ("departed_hub", "LHR", 30, "Departed Lahore hub")]),
    ("Shahid Mehmood", "Iqra Bibi", "FSD", "PEW", 2.4, "standard",
     "Textile samples", 144,
     [("created", "FSD", 144, "Booked at Faisalabad hub"),
      ("picked_up", "FSD", 142, "Collected from sender"),
      ("departed_hub", "FSD", 130, "Departed Faisalabad hub")]),
    ("Rabia Naz", "Danish Ali", "ISB", "LHR", 1.0, "express",
     "Signed contract", 20,
     [("created", "ISB", 20, "Booked at Islamabad hub"),
      ("picked_up", "ISB", 19, "Collected from sender"),
      ("arrived_at_hub", "LHR", 5, "Arrived at Lahore hub"),
      ("out_for_delivery", "LHR", 2, "Rider assigned for delivery")]),
    ("Imran Khalid", "Mahnoor Fatima", "MUL",  "KHI", 5.2, "standard",
     "Crockery set", 168,
     [("created", "MUL", 168, "Booked at Multan hub"),
      ("picked_up", "MUL", 166, "Collected from sender"),
      ("arrived_at_hub", "KHI", 60, "Arrived at Karachi hub"),
      ("out_for_delivery", "KHI", 30, "Rider assigned for delivery")]),
    ("Adeel Ahmed", "Kiran Shahzadi", "LHR", "FSD", 1.8, "standard",
     "Shoes", 72,
     [("created", "LHR", 72, "Booked at Lahore hub"),
      ("picked_up", "LHR", 70, "Collected from sender"),
      ("arrived_at_hub", "FSD", 40, "Arrived at Faisalabad hub"),
      ("out_for_delivery", "FSD", 28, "Rider assigned for delivery"),
      ("delivered", "FSD", 24, "Delivered, signed by receiver")]),
    ("Farhan Akhtar", "Amna Riaz", "KHI", "LHR", 0.9, "express",
     "Laptop charger", 96,
     [("created", "KHI", 96, "Booked at Karachi hub"),
      ("picked_up", "KHI", 95, "Collected from sender"),
      ("arrived_at_hub", "LHR", 60, "Arrived at Lahore hub"),
      ("out_for_delivery", "LHR", 52, "Rider assigned for delivery"),
      ("delivered", "LHR", 48, "Delivered, signed by receiver")]),
    ("Sadia Perveen", "Waqas Ahmad", "LHR", "LHR", 0.4, "express",
     "Birthday gift", 24,
     [("created", "LHR", 24, "Booked at Lahore hub"),
      ("picked_up", "LHR", 23, "Collected from sender"),
      ("out_for_delivery", "LHR", 20, "Rider assigned for delivery"),
      ("delivered", "LHR", 18, "Delivered, signed by receiver")]),
    ("Tariq Aziz", "Shazia Bano", "PEW", "ISB", 2.2, "standard",
     "Dry fruit box", 40,
     [("created", "PEW", 40, "Booked at Peshawar hub"),
      ("picked_up", "PEW", 38, "Collected from sender"),
      ("arrived_at_hub", "ISB", 12, "Arrived at Islamabad hub"),
      ("out_for_delivery", "ISB", 6, "Rider assigned for delivery"),
      ("failed_attempt", "ISB", 4, "Receiver not available, will retry")]),
    ("Naveed Aslam", "Farah Naz", "FSD", "MUL", 3.6, "standard",
     "Home decor items", 216,
     [("created", "FSD", 216, "Booked at Faisalabad hub"),
      ("picked_up", "FSD", 214, "Collected from sender"),
      ("arrived_at_hub", "MUL", 170, "Arrived at Multan hub"),
      ("out_for_delivery", "MUL", 150, "Rider assigned for delivery"),
      ("failed_attempt", "MUL", 148, "Address incomplete"),
      ("returned", "FSD", 48, "Returned to sender")]),
]


def seed_database(db: Session, now: datetime | None = None) -> dict:
    """Insert demo hubs and parcels once; return what is in the database."""
    moment = now or utcnow()
    hubs: dict[str, Hub] = {}
    for code, name, city, address in HUBS:
        hub = db.scalar(select(Hub).where(Hub.code == code))
        if hub is None:
            hub = Hub(code=code, name=name, city=city, address=address)
            db.add(hub)
            db.flush()
        hubs[code] = hub

    existing = db.scalar(select(func.count()).select_from(Parcel)) or 0
    if existing:
        db.commit()
        return {"hubs": len(hubs), "parcels": existing, "created": False}

    for index, row in enumerate(PARCELS, start=1):
        (sender, receiver, origin_code, destination_code, weight, service,
         description, booked_hours_ago, journey) = row
        origin, destination = hubs[origin_code], hubs[destination_code]
        booked_at = moment - timedelta(hours=booked_hours_ago)
        distance = distance_km(origin.city, destination.city)
        final_status, final_hub_code, final_hours_ago, _note = journey[-1]
        parcel = Parcel(
            tracking_code=code_for_serial(10_000_000 + index),
            sender_name=sender,
            receiver_name=receiver,
            description=description,
            origin_hub_id=origin.id,
            destination_hub_id=destination.id,
            current_hub_id=hubs[final_hub_code].id,
            weight_kg=weight,
            service_level=service,
            status=final_status,
            delivery_charge_pkr=delivery_charge_pkr(weight, distance, service),
            estimated_delivery_at=estimate_delivery(
                booked_at, origin.city, destination.city, service
            ),
            delivered_at=(
                moment - timedelta(hours=final_hours_ago)
                if final_status == "delivered" else None
            ),
            created_at=booked_at,
            updated_at=moment - timedelta(hours=final_hours_ago),
        )
        db.add(parcel)
        db.flush()
        for status, hub_code, hours_ago, note in journey:
            db.add(
                ScanEvent(
                    parcel_id=parcel.id,
                    hub_id=hubs[hub_code].id,
                    status=status,
                    note=note,
                    occurred_at=moment - timedelta(hours=hours_ago),
                )
            )
    db.commit()
    return {"hubs": len(hubs), "parcels": len(PARCELS), "created": True}
