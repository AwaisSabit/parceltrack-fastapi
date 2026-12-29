# ParcelTrack

A generic parcel tracking API built with FastAPI and SQLAlchemy. Staff book
parcels between city hubs and record scans as each parcel moves; customers
track their parcel publicly with its tracking code, no account needed.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Features

- Hubs in generic Pakistani cities (Lahore, Karachi, Islamabad, Faisalabad,
  Multan, Peshawar in the seed data), with more addable through the API.
- Parcels with generated tracking codes in the form `PT-XXXXXXXX-C`, where
  the last digit is a check digit: a mistyped code is rejected with a clear
  error before any database lookup.
- Sender/receiver details, origin and destination hub, weight in kg and a
  service level (`standard` or `express`).
- Status history as scan events: booked, picked up, arrived at hub,
  departed hub, out for delivery, delivered, delivery attempt failed,
  returned. Transitions are validated, so a delivered parcel can never jump
  back to in transit and steps cannot be skipped.
- Delivery estimate computed from the hub route leg (approximate road
  distance between hub cities) and the service level, plus a rupee delivery
  charge from weight, service and distance.
- Delayed detection: a parcel past its estimate that is not delivered or
  returned is flagged `is_delayed` everywhere it appears.
- Public tracking endpoint by code (no auth) returning the full timeline,
  current city, estimate and delayed flag.
- Staff write endpoints protected by an `X-API-Key` header.
- Parcel list with filters (status, current hub, service level, delayed),
  text search (code, sender, receiver, description) and pagination.
- Stats endpoint and a CSV export of all parcels.
- A seed command creating demo hubs and 15 parcels across every status,
  including three delayed ones. Safe to run twice.
- A simple home page showing headline counts (total, in transit, out for
  delivery, delivered, delayed), a `/health` endpoint and OpenAPI docs.

## Tech

- Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, SQLite, Uvicorn
- Pytest with FastAPI's test client (94 tests)

## Setup and run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m scripts.seed           # demo hubs and parcels
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/ for the headline counts and
http://127.0.0.1:8000/docs for the interactive API documentation.

## API key

Write endpoints (booking a parcel, recording a scan, adding a hub) need the
staff key in an `X-API-Key` header. For local development it defaults to
`dev-parceltrack-key`; set a real one anywhere reachable:

```bash
export PARCELTRACK_API_KEY="your-own-secret"
```

The database defaults to a local SQLite file; override it with
`PARCELTRACK_DATABASE_URL` (any SQLAlchemy URL).

## Example API calls

Book a parcel (staff, API key required):

```bash
curl -X POST http://127.0.0.1:8000/api/parcels \
  -H "X-API-Key: dev-parceltrack-key" \
  -H "Content-Type: application/json" \
  -d '{
        "sender_name": "Ahmed Raza",
        "receiver_name": "Fatima Noor",
        "description": "Box of books",
        "origin_hub_code": "LHR",
        "destination_hub_code": "KHI",
        "weight_kg": 2.0,
        "service_level": "standard"
      }'
```

The response carries the generated `tracking_code`, the delivery charge in
rupees and the estimated delivery time.

Record a scan event (staff, API key required):

```bash
curl -X POST http://127.0.0.1:8000/api/parcels/PT-10000001-9/events \
  -H "X-API-Key: dev-parceltrack-key" \
  -H "Content-Type: application/json" \
  -d '{"status": "picked_up", "hub_code": "LHR", "note": "Collected from sender"}'
```

Track a parcel publicly (no key; this is a seeded demo code):

```bash
curl http://127.0.0.1:8000/api/track/PT-10000011-6
```

Other useful endpoints: `GET /api/hubs`, `GET /api/parcels?status=delivered`,
`GET /api/parcels?delayed=true`, `GET /api/parcels?q=Fatima`,
`GET /api/stats`, `GET /api/export/parcels.csv`, `GET /health`.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Honest limits

- SQLite by default and a single shared API key: fine for learning and a
  small internal tool, not a multi-branch production deployment.
- Distances, transit times and charges are simple rules over approximate
  road kilometres between hub cities, not a routing engine or live traffic.
- No customer accounts, notifications, label printing or payment handling.
- The home page is a plain server-rendered summary; it was verified by
  fetching it and checking the counts, not by a visual browser check.
