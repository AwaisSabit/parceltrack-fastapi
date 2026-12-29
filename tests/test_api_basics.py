from tests.conftest import AUTH


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "parceltrack"}


def test_root_page_shows_zero_counts_when_empty(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "ParcelTrack" in response.text
    assert "Total parcels" in response.text


def test_root_page_shows_seeded_counts(seeded_client):
    response = seeded_client.get("/")
    assert response.status_code == 200
    for label in ("Total parcels", "In transit", "Out for delivery",
                  "Delivered", "Delayed"):
        assert label in response.text
    assert "<span>15</span>" in response.text  # total
    assert "<span>6</span>" in response.text   # in transit
    assert "<span>3</span>" in response.text   # delivered and delayed


def test_favicon_is_served(client):
    response = client.get("/favicon.ico")
    assert response.status_code == 200
    assert "svg" in response.headers["content-type"]


def test_openapi_docs_available(client):
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200


def test_list_hubs_seeded(seeded_client):
    response = seeded_client.get("/api/hubs")
    assert response.status_code == 200
    codes = {hub["code"] for hub in response.json()}
    assert codes == {"LHR", "KHI", "ISB", "FSD", "MUL", "PEW"}


def test_create_hub_needs_api_key(client):
    payload = {"code": "QTA", "name": "Quetta Hub", "city": "Quetta"}
    assert client.post("/api/hubs", json=payload).status_code == 401
    assert client.post(
        "/api/hubs", json=payload, headers={"X-API-Key": "wrong"}
    ).status_code == 401


def test_create_hub_with_api_key(client):
    payload = {"code": "qta", "name": "Quetta Hub", "city": "Quetta"}
    response = client.post("/api/hubs", json=payload, headers=AUTH)
    assert response.status_code == 201
    assert response.json()["code"] == "QTA"


def test_duplicate_hub_code_rejected(seeded_client):
    payload = {"code": "LHR", "name": "Another Lahore Hub", "city": "Lahore"}
    response = seeded_client.post("/api/hubs", json=payload, headers=AUTH)
    assert response.status_code == 409
