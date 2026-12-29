"""Staff write protection: a shared API key sent as X-API-Key."""

import hmac

from fastapi import Header, HTTPException

from .config import api_key


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Reject write requests that do not carry the staff API key."""
    if x_api_key is None or not hmac.compare_digest(x_api_key, api_key()):
        raise HTTPException(status_code=401, detail="a valid X-API-Key header is required")
