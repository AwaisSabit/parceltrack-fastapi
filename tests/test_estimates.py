from datetime import datetime, timedelta

import pytest

from app.estimates import (
    delivery_charge_pkr,
    distance_km,
    estimate_delivery,
    transit_hours,
)


def test_same_city_distance_is_zero():
    assert distance_km("Lahore", "Lahore") == 0


def test_distance_is_symmetric():
    assert distance_km("Lahore", "Karachi") == distance_km("Karachi", "Lahore") == 1030


def test_unknown_pair_uses_default_leg():
    assert distance_km("Lahore", "Quetta") == 500


def test_same_city_transit_hours():
    assert transit_hours(0, "standard") == 24
    assert transit_hours(0, "express") == 6


def test_long_route_standard_is_four_days():
    # Lahore -> Karachi, 1030 km: 24 + ceil(1030/350)*24 = 96 hours.
    assert transit_hours(1030, "standard") == 96


def test_express_is_faster_than_standard():
    for distance in (130, 270, 460, 1030, 1550):
        assert transit_hours(distance, "express") < transit_hours(distance, "standard")


def test_estimate_adds_transit_hours():
    start = datetime(2026, 12, 29, 10, 0)
    assert estimate_delivery(start, "Lahore", "Islamabad", "standard") == start + timedelta(hours=48)
    assert estimate_delivery(start, "Lahore", "Lahore", "express") == start + timedelta(hours=6)


def test_unknown_service_level_rejected():
    with pytest.raises(ValueError):
        transit_hours(100, "overnight")
    with pytest.raises(ValueError):
        delivery_charge_pkr(1, 100, "overnight")


def test_base_charge_for_first_kilo():
    assert delivery_charge_pkr(1.0, 130, "standard") == 250
    assert delivery_charge_pkr(0.5, 130, "express") == 450


def test_extra_weight_is_rounded_up():
    # 3.2 kg standard: 250 + ceil(2.2)=3 extra kg * 80.
    assert delivery_charge_pkr(3.2, 130, "standard") == 250 + 3 * 80


def test_long_haul_surcharge():
    assert delivery_charge_pkr(1.0, 1030, "standard") == 250 + 150
    assert delivery_charge_pkr(1.0, 800, "standard") == 250


def test_weight_must_be_positive():
    with pytest.raises(ValueError):
        delivery_charge_pkr(0, 100, "standard")
