from app.tracking import code_for_serial
from tests.conftest import AUTH

CREATED = code_for_serial(10_000_001)     # status: created
OUT = code_for_serial(10_000_009)         # status: out_for_delivery
DELIVERED = code_for_serial(10_000_011)   # status: delivered
FAILED = code_for_serial(10_000_014)      # status: failed_attempt


def test_scan_needs_api_key(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{CREATED}/events", json={"status": "picked_up"}
    )
    assert response.status_code == 401


def test_valid_scan_moves_parcel_forward(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{CREATED}/events",
        json={"status": "picked_up", "hub_code": "LHR", "note": "Collected"},
        headers=AUTH,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "picked_up"
    assert body["events"][-1]["note"] == "Collected"


def test_delivery_scan_sets_delivered_at(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{OUT}/events", json={"status": "delivered"}, headers=AUTH
    )
    assert response.status_code == 200
    assert response.json()["delivered_at"] is not None


def test_failed_attempt_can_go_out_again(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{FAILED}/events",
        json={"status": "out_for_delivery"},
        headers=AUTH,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "out_for_delivery"


def test_skipping_steps_is_rejected(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{CREATED}/events", json={"status": "delivered"}, headers=AUTH
    )
    assert response.status_code == 409


def test_delivered_parcel_cannot_move_again(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{DELIVERED}/events",
        json={"status": "picked_up"},
        headers=AUTH,
    )
    assert response.status_code == 409


def test_scan_with_unknown_hub_is_rejected(seeded_client):
    response = seeded_client.post(
        f"/api/parcels/{CREATED}/events",
        json={"status": "picked_up", "hub_code": "XXX"},
        headers=AUTH,
    )
    assert response.status_code == 422


def test_scan_for_unknown_parcel_is_404(seeded_client):
    code = code_for_serial(55_555_555)
    response = seeded_client.post(
        f"/api/parcels/{code}/events", json={"status": "picked_up"}, headers=AUTH
    )
    assert response.status_code == 404


def test_scan_with_bad_check_digit_is_400(seeded_client):
    bad = CREATED[:-1] + str((int(CREATED[-1]) + 1) % 10)
    response = seeded_client.post(
        f"/api/parcels/{bad}/events", json={"status": "picked_up"}, headers=AUTH
    )
    assert response.status_code == 400
