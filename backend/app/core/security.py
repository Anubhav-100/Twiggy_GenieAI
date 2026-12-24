from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from backend.app.core.config import Settings, get_settings

_password_hash = PasswordHash.recommended()
_DEV_FALLBACK_SECRET = "twiggy-dev-insecure-jwt-secret-change-in-prod"


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    return _password_hash.verify(password, password_hash)


def _get_jwt_secret(settings: Settings | None = None) -> str:
    resolved = settings or get_settings()
    if resolved.jwt_secret.strip():
        return resolved.jwt_secret.strip()
    if resolved.app_env == "production":
        raise ValueError("JWT_SECRET must be configured in production.")
    return _DEV_FALLBACK_SECRET


def create_access_token(
    user_id: uuid.UUID,
    email: str,
    expires_minutes: int | None = None,
    settings: Settings | None = None,
) -> str:
    """Create a signed JWT bearer token bound to the given user ID."""
    resolved = settings or get_settings()
    expire_delta = timedelta(
        minutes=expires_minutes if expires_minutes is not None else resolved.jwt_expire_minutes
    )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + expire_delta,
    }
    return jwt.encode(payload, _get_jwt_secret(resolved), algorithm=resolved.jwt_algorithm)


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, object]:
    """Decode and validate a JWT bearer token."""
    resolved = settings or get_settings()
    return jwt.decode(
        token,
        _get_jwt_secret(resolved),
        algorithms=[resolved.jwt_algorithm],
    )
