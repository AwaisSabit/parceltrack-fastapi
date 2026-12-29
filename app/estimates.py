"""Rule-based delivery estimates and charges from hub route legs.

Distances are approximate road kilometres between the seeded hub cities.
They are planning numbers for a demo, not a routing engine.
"""

import math
from datetime import datetime, timedelta

# Approximate road distance in km between hub cities (symmetric).
_DISTANCES_KM = {
    frozenset(("Lahore", "Karachi")): 1030,
    frozenset(("Lahore", "Islamabad")): 270,
    frozenset(("Lahore", "Faisalabad")): 130,
    frozenset(("Lahore", "Multan")): 340,
    frozenset(("Lahore", "Peshawar")): 460,
    frozenset(("Karachi", "Islamabad")): 1400,
    frozenset(("Karachi", "Faisalabad")): 1100,
    frozenset(("Karachi", "Multan")): 920,
    frozenset(("Karachi", "Peshawar")): 1550,
    frozenset(("Islamabad", "Faisalabad")): 350,
    frozenset(("Islamabad", "Multan")): 590,
    frozenset(("Islamabad", "Peshawar")): 185,
    frozenset(("Faisalabad", "Multan")): 240,
    frozenset(("Faisalabad", "Peshawar")): 520,
    frozenset(("Multan", "Peshawar")): 720,
}

SERVICE_LEVELS = ("standard", "express")
DEFAULT_DISTANCE_KM = 500  # used for a city pair we have no leg for


def distance_km(origin_city: str, destination_city: str) -> int:
    """Approximate road distance between two hub cities."""
    if origin_city == destination_city:
        return 0
    return _DISTANCES_KM.get(
        frozenset((origin_city, destination_city)), DEFAULT_DISTANCE_KM
    )


def transit_hours(distance: int, service_level: str) -> int:
    """Hours a parcel is expected to need for one route leg."""
    if service_level not in SERVICE_LEVELS:
        raise ValueError(f"unknown service level: {service_level}")
    if distance == 0:  # same-city delivery
        return 6 if service_level == "express" else 24
    if service_level == "express":
        return 12 + math.ceil(distance / 700) * 12
    return 24 + math.ceil(distance / 350) * 24


def estimate_delivery(
    start: datetime, origin_city: str, destination_city: str, service_level: str
) -> datetime:
    """Estimated delivery moment for a parcel booked at ``start``."""
    hours = transit_hours(distance_km(origin_city, destination_city), service_level)
    return start + timedelta(hours=hours)


def delivery_charge_pkr(weight_kg: float, distance: int, service_level: str) -> int:
    """Simple rupee charge: base fare, extra weight, long-haul surcharge."""
    if service_level not in SERVICE_LEVELS:
        raise ValueError(f"unknown service level: {service_level}")
    if weight_kg <= 0:
        raise ValueError("weight must be positive")
    base = 450 if service_level == "express" else 250
    per_extra_kg = 140 if service_level == "express" else 80
    extra_kg = math.ceil(max(0.0, weight_kg - 1.0))
    long_haul = 150 if distance > 800 else 0
    return base + extra_kg * per_extra_kg + long_haul
