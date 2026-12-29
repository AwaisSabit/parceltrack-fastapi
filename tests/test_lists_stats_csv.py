import csv
import io


def test_list_all_seeded_parcels(seeded_client):
    body = seeded_client.get("/api/parcels").json()
    assert len(body) == 15
    assert all(parcel["events"] == [] for parcel in body)


def test_filter_by_status(seeded_client):
    body = seeded_client.get("/api/parcels", params={"status": "delivered"}).json()
    assert len(body) == 3
    assert all(parcel["status"] == "delivered" for parcel in body)


def test_filter_by_current_hub(seeded_client):
    body = seeded_client.get("/api/parcels", params={"hub_code": "LHR"}).json()
    assert body
    assert all(parcel["current_hub_code"] == "LHR" for parcel in body)


def test_filter_by_unknown_hub_returns_empty(seeded_client):
    assert seeded_client.get(
        "/api/parcels", params={"hub_code": "XXX"}
    ).json() == []


def test_filter_delayed_only(seeded_client):
    body = seeded_client.get("/api/parcels", params={"delayed": "true"}).json()
    assert len(body) == 3
    assert all(parcel["is_delayed"] for parcel in body)


def test_filter_not_delayed(seeded_client):
    body = seeded_client.get("/api/parcels", params={"delayed": "false"}).json()
    assert len(body) == 12
    assert not any(parcel["is_delayed"] for parcel in body)


def test_filter_by_service_level(seeded_client):
    body = seeded_client.get(
        "/api/parcels", params={"service_level": "express"}
    ).json()
    assert len(body) == 5
    assert all(parcel["service_level"] == "express" for parcel in body)


def test_search_by_receiver_name(seeded_client):
    body = seeded_client.get("/api/parcels", params={"q": "Fatima Noor"}).json()
    assert len(body) == 1
    assert body[0]["receiver_name"] == "Fatima Noor"


def test_search_by_description(seeded_client):
    body = seeded_client.get("/api/parcels", params={"q": "books"}).json()
    assert len(body) == 1


def test_pagination_limit_and_offset(seeded_client):
    first = seeded_client.get("/api/parcels", params={"limit": 5}).json()
    rest = seeded_client.get(
        "/api/parcels", params={"limit": 5, "offset": 5}
    ).json()
    assert len(first) == len(rest) == 5
    assert {p["tracking_code"] for p in first}.isdisjoint(
        p["tracking_code"] for p in rest
    )


def test_stats_match_seeded_scope(seeded_client):
    body = seeded_client.get("/api/stats").json()
    assert body["total"] == 15
    assert body["in_transit"] == 6
    assert body["out_for_delivery"] == 2
    assert body["delivered"] == 3
    assert body["delayed"] == 3
    assert body["hubs"] == 6
    assert sum(body["by_status"].values()) == 15


def test_csv_export_has_header_and_rows(seeded_client):
    response = seeded_client.get("/api/export/parcels.csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 15
    assert rows[0]["tracking_code"].startswith("PT-")
    assert {row["is_delayed"] for row in rows} <= {"true", "false"}
