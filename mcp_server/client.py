from __future__ import annotations

from typing import Any

import httpx

from backend.app.core.config import get_settings

DEFAULT_COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"


class CommerceApiError(RuntimeError):
    """Raised when the Commerce Backend API returns an error response."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Commerce API error ({status_code}): {detail}")


class CommerceApiClient:
    """Async HTTP client for delegating MCP tool calls to the Commerce Backend API."""

    def __init__(
        self,
        base_url: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        configured = settings.commerce_api_base_url.strip()
        self.base_url = (base_url or configured or DEFAULT_COMMERCE_API_BASE_URL).rstrip("/")
        self.transport = transport

    async def request(
        self,
        method: str,
        path: str,
        token: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an authenticated async HTTP request against the Commerce API."""
        cleaned_params = (
            {k: v for k, v in params.items() if v is not None} if params is not None else None
        )
        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient(
            base_url=self.base_url,
            transport=self.transport,
            timeout=15.0,
        ) as client:
            response = await client.request(
                method=method,
                url=path,
                headers=headers,
                params=cleaned_params,
                json=json_body,
            )

        if response.status_code >= 400:
            try:
                body = response.json()
                detail = str(body.get("detail", response.text))
            except ValueError:
                detail = response.text
            raise CommerceApiError(response.status_code, detail)

        return response.json()
