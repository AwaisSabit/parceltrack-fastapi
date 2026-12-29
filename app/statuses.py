"""Parcel statuses and the moves allowed between them."""

STATUSES = (
    "created",
    "picked_up",
    "arrived_at_hub",
    "departed_hub",
    "out_for_delivery",
    "delivered",
    "failed_attempt",
    "returned",
)

STATUS_LABELS = {
    "created": "Booked",
    "picked_up": "Picked up",
    "arrived_at_hub": "Arrived at hub",
    "departed_hub": "Departed hub",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "failed_attempt": "Delivery attempt failed",
    "returned": "Returned to sender",
}

# A parcel can only move forward through the network. Delivered and
# returned are final: nothing may follow them.
ALLOWED_TRANSITIONS = {
    "created": {"picked_up"},
    "picked_up": {"arrived_at_hub", "departed_hub", "out_for_delivery"},
    "arrived_at_hub": {"departed_hub", "out_for_delivery", "returned"},
    "departed_hub": {"arrived_at_hub", "out_for_delivery"},
    "out_for_delivery": {"delivered", "failed_attempt"},
    "failed_attempt": {"out_for_delivery", "arrived_at_hub", "returned"},
    "delivered": set(),
    "returned": set(),
}

TERMINAL_STATUSES = {"delivered", "returned"}
IN_TRANSIT_STATUSES = {"picked_up", "arrived_at_hub", "departed_hub"}


def can_transition(current: str, new: str) -> bool:
    """True when a parcel may move from ``current`` to ``new``."""
    return new in ALLOWED_TRANSITIONS.get(current, set())


def next_statuses(current: str) -> list[str]:
    """Sorted list of statuses reachable from ``current``."""
    return sorted(ALLOWED_TRANSITIONS.get(current, set()))
