"""ORM models: hubs, parcels and their scan-event history."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Current UTC time as a naive datetime (SQLite stores naive values)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Hub(Base):
    """A sorting / dispatch hub in one city."""

    __tablename__ = "hubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(80), index=True)
    address: Mapped[str] = mapped_column(String(255), default="")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Hub {self.code} {self.city}>"


class Parcel(Base):
    """One parcel travelling from an origin hub to a destination hub."""

    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(primary_key=True)
    tracking_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    sender_name: Mapped[str] = mapped_column(String(120))
    sender_phone: Mapped[str] = mapped_column(String(32), default="")
    receiver_name: Mapped[str] = mapped_column(String(120))
    receiver_phone: Mapped[str] = mapped_column(String(32), default="")
    receiver_address: Mapped[str] = mapped_column(String(255), default="")
    description: Mapped[str] = mapped_column(String(255), default="")
    origin_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    destination_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    current_hub_id: Mapped[int | None] = mapped_column(
        ForeignKey("hubs.id"), nullable=True
    )
    weight_kg: Mapped[float] = mapped_column(Float)
    service_level: Mapped[str] = mapped_column(String(16), default="standard")
    status: Mapped[str] = mapped_column(String(32), default="created", index=True)
    delivery_charge_pkr: Mapped[int] = mapped_column(Integer, default=0)
    estimated_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )

    origin_hub: Mapped[Hub] = relationship(foreign_keys=[origin_hub_id])
    destination_hub: Mapped[Hub] = relationship(foreign_keys=[destination_hub_id])
    current_hub: Mapped[Hub | None] = relationship(foreign_keys=[current_hub_id])
    events: Mapped[list["ScanEvent"]] = relationship(
        back_populates="parcel", order_by="ScanEvent.occurred_at, ScanEvent.id"
    )


class ScanEvent(Base):
    """One status scan in a parcel's history."""

    __tablename__ = "scan_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id"), index=True)
    hub_id: Mapped[int | None] = mapped_column(ForeignKey("hubs.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    note: Mapped[str] = mapped_column(Text, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    parcel: Mapped[Parcel] = relationship(back_populates="events")
    hub: Mapped[Hub | None] = relationship()
