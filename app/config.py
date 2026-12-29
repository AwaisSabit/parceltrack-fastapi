"""Runtime settings read from environment variables."""

import os

# Development default only. Set PARCELTRACK_API_KEY to a real secret
# anywhere the API is reachable by other people.
DEFAULT_API_KEY = "dev-parceltrack-key"


def api_key() -> str:
    """Return the staff API key, from the environment when set."""
    return os.environ.get("PARCELTRACK_API_KEY", DEFAULT_API_KEY)


def database_url() -> str:
    """Return the SQLAlchemy database URL (SQLite by default)."""
    return os.environ.get("PARCELTRACK_DATABASE_URL", "sqlite:///./parceltrack.db")
