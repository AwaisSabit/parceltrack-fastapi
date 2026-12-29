"""Request and response shapes for the API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ServiceLevel = Literal["standard", "express"]
StatusName = Literal[
    "created",
    "picked_up",
    "arrived_at_hub",
    "departed_hub",
    "out_for_delivery",
    "delivered",
    "failed_attempt",
    "returned",
]


class HubIn(BaseModel):
    code: str = Field(min_length=2, max_length=8)
    name: str = Field(min_length=1, max_length=120)
    city: str = Field(min_length=1, max_length=80)
    address: str = Field(default="", max_length=255)


class HubOut(HubIn):
    id: int


class ParcelIn(BaseModel):
    sender_name: str = Field(min_length=1, max_length=120)
    sender_phone: str = Field(default="", max_length=32)
    receiver_name: str = Field(min_length=1, max_length=120)
    receiver_phone: str = Field(default="", max_length=32)
    receiver_address: str = Field(default="", max_length=255)
    description: str = Field(default="", max_length=255)
    origin_hub_code: str = Field(min_length=2, max_length=8)
    destination_hub_code: str = Field(min_length=2, max_length=8)
    weight_kg: float = Field(gt=0, le=200)
    service_level: ServiceLevel = "standard"


class EventIn(BaseModel):
    status: StatusName
    hub_code: str | None = Field(default=None, max_length=8)
    note: str = Field(default="", max_length=500)


class EventOut(BaseModel):
    status: str
    status_label: str
    hub_code: str | None
    hub_city: str | None
    note: str
    occurred_at: datetime


class ParcelOut(BaseModel):
    tracking_code: str
    sender_name: str
    receiver_name: str
    description: str
    origin_hub_code: str
    origin_city: str
    destination_hub_code: str
    destination_city: str
    current_hub_code: str | None
    current_city: str | None
    weight_kg: float
    service_level: str
    status: str
    status_label: str
    delivery_charge_pkr: int
    estimated_delivery_at: datetime | None
    delivered_at: datetime | None
    is_delayed: bool
    created_at: datetime
    events: list[EventOut] = []
