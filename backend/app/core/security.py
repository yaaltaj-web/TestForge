from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import uuid4

import bcrypt
import jwt

from app.core.config import get_settings


class TokenError(Exception):
    """Raised when a JWT is missing, malformed, expired, or revoked."""


@dataclass(frozen=True)
class TokenClaims:
    """Verified claims extracted from an access JWT."""

    user_id: int
    role: str
    jti: str
    exp: datetime


class TokenRevocationStore:
    """In-memory store for revoked JWT identifiers until their expiry."""

    def __init__(self) -> None:
        self._revoked: dict[str, float] = {}
        self._lock = Lock()

    def revoke(self, jti: str, exp: datetime) -> None:
        """Mark a token identifier as revoked until its expiration timestamp."""
        now_ts = datetime.now(timezone.utc).timestamp()
        with self._lock:
            self._prune_locked(now_ts)
            self._revoked[jti] = exp.timestamp()

    def is_revoked(self, jti: str) -> bool:
        """Return True if the token identifier has been revoked and not yet pruned."""
        now_ts = datetime.now(timezone.utc).timestamp()
        with self._lock:
            self._prune_locked(now_ts)
            return jti in self._revoked

    def clear(self) -> None:
        """Clear all revoked tokens (primarily for isolated testing)."""
        with self._lock:
            self._revoked.clear()

    def _prune_locked(self, now_ts: float) -> None:
        expired = [token_id for token_id, exp_ts in self._revoked.items() if exp_ts <= now_ts]
        for token_id in expired:
            del self._revoked[token_id]


revocation_store = TokenRevocationStore()


def hash_password(plain: str, cost: int | None = None) -> str:
    """Hash a plaintext password using bcrypt with cost >= 10 (NFR-1)."""
    rounds = cost if cost is not None else get_settings().bcrypt_cost
    if rounds < 10:
        raise ValueError("bcrypt cost must be at least 10")
    hashed = bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=rounds))
    return hashed.decode("utf-8")


def verify_password(plain: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain or not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    user_id: int,
    role: str = "user",
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT configured with the 30-minute inactivity expiration (NFR-2)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_inactivity_minutes)
    )
    exp = now + delta
    payload = {
        "sub": str(user_id),
        "role": role,
        "jti": uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> TokenClaims:
    """Decode and validate a JWT signature, expiry, and revocation status."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "jti"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired authentication token") from exc

    jti = str(payload["jti"])
    if revocation_store.is_revoked(jti):
        raise TokenError("Authentication token has been revoked")

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise TokenError("Malformed token subject") from exc

    exp_dt = datetime.fromtimestamp(float(payload["exp"]), tz=timezone.utc)
    return TokenClaims(
        user_id=user_id,
        role=str(payload.get("role", "user")),
        jti=jti,
        exp=exp_dt,
    )
