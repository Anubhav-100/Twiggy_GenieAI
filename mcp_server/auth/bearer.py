from __future__ import annotations

import uuid

import jwt
from fastmcp.server.dependencies import get_http_headers
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.app.core.security import decode_access_token


def extract_bearer_token(authorization_header: str | None) -> str:
    """Extract the bearer token from an HTTP Authorization header."""
    if not authorization_header:
        raise ValueError("Missing Authorization header.")
    parts = authorization_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise ValueError("Authorization header must use Bearer <token> format.")
    return parts[1].strip()


def validate_bearer_token(token: str) -> uuid.UUID:
    """Validate a JWT bearer token and return the authenticated user UUID."""
    try:
        payload = decode_access_token(token)
        return uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise ValueError("Invalid or expired bearer token.") from exc


def get_request_bearer_token() -> str:
    """Resolve and validate the bearer token from the current MCP HTTP request headers."""
    headers = get_http_headers(include_all=True)
    auth_header = headers.get("authorization")
    token = extract_bearer_token(auth_header)
    validate_bearer_token(token)
    return token


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Enforce bearer token authentication on incoming MCP HTTP requests."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        try:
            token = extract_bearer_token(request.headers.get("authorization"))
            validate_bearer_token(token)
        except ValueError as exc:
            return JSONResponse(
                status_code=401,
                content={"detail": str(exc)},
                headers={"WWW-Authenticate": "Bearer"},
            )
        return await call_next(request)
