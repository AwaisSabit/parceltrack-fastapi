from app.tracking import code_for_serial, is_valid_code
from tests.conftest import AUTH

BOOKING = {
    "sender_name": "Ahmed Raza",
    "receiver_name": "Fatima Noor",
    "description": "Box of books",
    "origin_hub_code": "LHR",
    "destination_hub_code": "KHI",
    "weight_kg": 2.0,
    "service_level": "standard",
}


def test_booking_needs_api_key(seeded_client):
    assert seeded_client.post("/api/parcels", json=BOOKING).status_code == 401
    wrong = seeded_client.post(
        "/api/parcels", json=BOOKING, headers={"X-API-Key": "nope"}
    )
    assert wrong.status_code == 401


def test_booking_creates_parcel_with_code_estimate_and_charge(seeded_client):
    response = seeded_client.post("/api/parcels", json=BOOKING, headers=AUTH)
    assert response.status_code == 201
    body = response.json()
    assert is_valid_code(body["tracking_code"])
    assert body["status"] == "created"
    assert body["origin_city"] == "Lahore"
    assert body["destination_city"] == "Karachi"
    # 2 kg standard over 1030 km: 250 + 1*80 + 150 long haul.
    assert body["delivery_charge_pkr"] == 480
    assert body["estimated_delivery_at"] > body["created_at"]
    assert body["is_delayed"] is False
    assert len(body["events"]) == 1
    assert body["events"][0]["status"] == "created"


def test_booking_with_unknown_hub_is_rejected(seeded_client):
    payload = {**BOOKING, "destination_hub_code": "XXX"}
    response = seeded_client.post("/api/parcels", json=payload, headers=AUTH)
    assert response.status_code == 422


def test_booking_rejects_bad_weight_and_service(seeded_client):
    assert seeded_client.post(
        "/api/parcels", json={**BOOKING, "weight_kg": 0}, headers=AUTH
    ).status_code == 422
    assert seeded_client.post(
        "/api/parcels", json={**BOOKING, "service_level": "overnight"}, headers=AUTH
    ).status_code == 422


def test_public_tracking_returns_timeline(seeded_client):
    code = code_for_serial(10_000_011)  # a delivered seed parcel
    response = seeded_client.get(f"/api/track/{code}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "delivered"
    assert body["is_delayed"] is False
    assert [event["status"] for event in body["events"]] == [
        "created", "picked_up", "arrived_at_hub", "out_for_delivery", "delivered",
    ]


def test_public_tracking_accepts_lowercase(seeded_client):
    code = code_for_serial(10_000_001)
    assert seeded_client.get(f"/api/track/{code.lower()}").status_code == 200


def test_public_tracking_rejects_bad_check_digit(seeded_client):
    code = code_for_serial(10_000_001)
    bad = code[:-1] + str((int(code[-1]) + 1) % 10)
    response = seeded_client.get(f"/api/track/{bad}")
    assert response.status_code == 400


def test_public_tracking_rejects_malformed_code(seeded_client):
    assert seeded_client.get("/api/track/not-a-code").status_code == 400


def test_public_tracking_unknown_valid_code_is_404(seeded_client):
    code = code_for_serial(55_555_555)
    assert seeded_client.get(f"/api/track/{code}").status_code == 404


def test_delayed_seed_parcel_is_flagged(seeded_client):
    code = code_for_serial(10_000_006)  # Karachi -> Islamabad, long overdue
    body = seeded_client.get(f"/api/track/{code}").json()
    assert body["is_delayed"] is True
