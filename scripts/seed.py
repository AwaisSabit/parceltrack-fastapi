"""Seed the configured database with demo hubs and parcels.

Run from the project root:  python -m scripts.seed
Safe to run again; existing parcels are left untouched.
"""

from app.database import SessionLocal, init_db
from app.seed import seed_database


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        result = seed_database(db)
    finally:
        db.close()
    action = "Seeded" if result["created"] else "Already seeded:"
    print(f"{action} {result['hubs']} hubs, {result['parcels']} parcels.")


if __name__ == "__main__":
    main()
