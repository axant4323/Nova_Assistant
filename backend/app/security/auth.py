import hashlib
import secrets
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, Request, status

from app.core.config import settings


def generate_device_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class RateLimiter:
    """Simple in-memory sliding-window rate limiter per key."""

    def __init__(self, max_per_minute: int) -> None:
        self.max_per_minute = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        window = self._hits[key]
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= self.max_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
            )
        window.append(now)


async def require_device_or_admin_auth(
    request: Request,
    authorization: str | None = Header(default=None),
) -> str:
    """Validate Bearer token against admin bootstrap token or registered device tokens."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty bearer token",
        )

    if secrets.compare_digest(token, settings.admin_bootstrap_token):
        return "admin"

    db = request.app.state.db
    token_digest = hash_token(token)
    devices = await db.list_devices()
    for dev in devices:
        full_dev = await db.get_device(dev["device_id"])
        if full_dev and secrets.compare_digest(full_dev["token_hash"], token_digest):
            return full_dev["device_id"]

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid device token",
    )

