from __future__ import annotations

from typing import Any

import httpx

from agent.config import get_agent_settings


async def fetch_verified_profile(
    token: str,
    commerce_base_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Fetch the authenticated user's verified profile from GET /api/me."""
    if not token or not token.strip():
        raise ValueError("Bearer token is required to fetch verified user profile.")

    base_url = (commerce_base_url or get_agent_settings().resolved_commerce_url()).rstrip("/")
    async with httpx.AsyncClient(
        base_url=base_url,
        transport=transport,
        timeout=10.0,
    ) as client:
        response = await client.get(
            "/api/me",
            headers={"Authorization": f"Bearer {token.strip()}"},
        )
    response.raise_for_status()
    payload = response.json()
    profile = payload.get("profile") or {}
    return {
        "email": payload.get("email"),
        "full_name": payload.get("full_name"),
        "city": profile.get("city"),
        "address": profile.get("address"),
        "lat": profile.get("lat"),
        "lng": profile.get("lng"),
        "diet": profile.get("diet", "veg"),
        "allergens": list(profile.get("allergens") or []),
        "default_budget": profile.get("default_budget"),
    }
