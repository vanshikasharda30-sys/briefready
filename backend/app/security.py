"""Passwords, session tokens and a small in-process rate limiter."""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Request, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AppError
from app.models import AuthSession, User

COOKIE = "briefready_session"
_hasher = PasswordHasher()
# Verified against when an account does not exist, so response time does not reveal that.
_DUMMY = _hasher.hash(secrets.token_hex(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    try:
        return _hasher.verify(stored or _DUMMY, password) and stored is not None
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, response: Response, user: User, expires_at: datetime) -> None:
    """Opaque token in an httpOnly cookie; only its hash is stored, so sessions can be revoked."""
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(user_id=user.id, token_hash=hash_token(token), expires_at=expires_at))
    response.set_cookie(
        COOKIE, token, expires=expires_at, httponly=True, samesite="lax",
        secure=get_settings().cookie_secure, path="/")


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, seconds: int) -> None:
        if not get_settings().rate_limit_enabled:
            return
        t = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:
                self._hits.clear()
            hits = self._hits[key]
            while hits and hits[0] < t - seconds:
                hits.popleft()
            if len(hits) >= limit:
                raise AppError(429, "rate_limited", "Too many requests. Please wait a little and try again.")
            hits.append(t)


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
