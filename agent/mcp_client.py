from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Literal

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from agent.config import get_agent_settings

REQUIRED_MCP_TOOLS: tuple[str, ...] = (
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
)

DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]
VegTypeLiteral = Literal["veg", "egg", "nonveg"]


class McpToolExecutionError(RuntimeError):
    """Raised when an MCP tool call fails or returns an error."""

    def __init__(self, tool_name: str, detail: str) -> None:
        self.tool_name = tool_name
        self.detail = detail
        super().__init__(f"MCP tool '{tool_name}' failed: {detail}")


class SearchRestaurantsArgs(BaseModel):
    city: str | None = Field(default=None, description="City name (e.g. Bengaluru, Delhi, Mumbai).")
    cuisine: str | None = Field(default=None, description="Cuisine filter (e.g. South Indian, Chinese).")
    min_rating: float | None = Field(default=None, description="Minimum restaurant rating (0-5).")
    is_open: bool | None = Field(default=True, description="Filter open restaurants.")
    max_price_band: int | None = Field(default=None, description="Maximum price band (1-3).")
    q: str | None = Field(default=None, description="Search query for restaurant name or cuisine.")
    max_eta: int | None = Field(default=None, description="Maximum delivery ETA in minutes.")


class GetMenuArgs(BaseModel):
    restaurant_id: str = Field(description="Restaurant ID such as R001.")
    veg_type: VegTypeLiteral | None = Field(default=None, description="Filter by veg, egg, or nonveg.")
    diet: DietLiteral | None = Field(default=None, description="Filter by user diet: veg, jain, eggetarian, nonveg.")
    jain_friendly: bool | None = Field(default=None, description="Only Jain-friendly dishes if true.")
    max_spice_level: int | None = Field(default=None, description="Maximum spice level (0-5).")
    min_price: int | None = Field(default=None, description="Minimum dish price in INR.")
    max_price: int | None = Field(default=None, description="Maximum dish price in INR.")
    min_rating: float | None = Field(default=None, description="Minimum dish rating.")
    exclude_allergens: list[str] | None = Field(default=None, description="Allergens to exclude.")


class AddToCartArgs(BaseModel):
    dish_id: str = Field(description="Dataset dish ID such as D0001.")
    quantity: int = Field(default=1, ge=1, le=50, description="Positive quantity to add.")


class ViewCartArgs(BaseModel):
    pass


class PreviewOrderArgs(BaseModel):
    pass


class PlaceOrderArgs(BaseModel):
    confirmation_id: str = Field(description="Exact confirmation_id returned by preview_order.")
    confirm_high_value: bool = Field(
        default=False,
        description="Set true only after explicit user re-confirmation when total exceeds ₹2,000.",
    )


class TrackOrderArgs(BaseModel):
    order_id: str = Field(description="UUID of the order to track.")


class CancelOrderArgs(BaseModel):
    order_id: str = Field(description="UUID of the order to cancel (PLACED or ACCEPTED only).")


TOOL_ARG_SCHEMAS: dict[str, type[BaseModel]] = {
    "search_restaurants": SearchRestaurantsArgs,
    "get_menu": GetMenuArgs,
    "add_to_cart": AddToCartArgs,
    "view_cart": ViewCartArgs,
    "preview_order": PreviewOrderArgs,
    "place_order": PlaceOrderArgs,
    "track_order": TrackOrderArgs,
    "cancel_order": CancelOrderArgs,
}


def _extract_tool_payload(call_result: Any) -> dict[str, Any]:
    structured = getattr(call_result, "structured_content", None)
    if isinstance(structured, dict):
        return structured
    content = getattr(call_result, "content", None) or []
    if content:
        text = getattr(content[0], "text", "")
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
                return {"result": parsed}
            except json.JSONDecodeError:
                return {"result": text}
    return {}


class TwiggyMcpClient:
    """Async MCP client wrapper connecting Genie to the authenticated /mcp server."""

    def __init__(
        self,
        token: str,
        mcp_url: str | None = None,
        httpx_client_factory: Callable[..., Any] | None = None,
    ) -> None:
        if not token or not token.strip():
            raise ValueError("A non-empty bearer token is required for MCP client authentication.")
        settings = get_agent_settings()
        self._token = token.strip()
        self.mcp_url = mcp_url or settings.resolved_mcp_url()
        self._httpx_client_factory = httpx_client_factory
        self._active_client: Client | None = None

    def _build_client(self) -> Client:
        transport = StreamableHttpTransport(
            url=self.mcp_url,
            headers={"Authorization": f"Bearer {self._token}"},
            httpx_client_factory=self._httpx_client_factory,
        )
        return Client(transport)

    async def __aenter__(self) -> TwiggyMcpClient:
        self._active_client = self._build_client()
        await self._active_client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._active_client is not None:
            await self._active_client.__aexit__(exc_type, exc, tb)
            self._active_client = None

    async def list_tools(self) -> list[dict[str, Any]]:
        """Discover available MCP tools asynchronously."""
        if self._active_client is not None:
            tools = await self._active_client.list_tools()
        else:
            async with self._build_client() as client:
                tools = await client.list_tools()
        return [
            {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": getattr(tool, "input_schema", None),
            }
            for tool in tools
        ]

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Invoke an MCP tool asynchronously and return its structured JSON payload."""
        cleaned_args = {k: v for k, v in (arguments or {}).items() if v is not None}
        try:
            if self._active_client is not None:
                result = await self._active_client.call_tool(tool_name, cleaned_args)
            else:
                async with self._build_client() as client:
                    result = await client.call_tool(tool_name, cleaned_args)
        except ToolError as exc:
            raise McpToolExecutionError(tool_name, str(exc)) from exc
        except Exception as exc:
            raise McpToolExecutionError(tool_name, f"MCP transport error: {exc}") from exc

        if getattr(result, "is_error", False):
            payload = _extract_tool_payload(result)
            detail = str(payload.get("result") or payload or "Tool returned an error.")
            raise McpToolExecutionError(tool_name, detail)

        return _extract_tool_payload(result)

    async def build_langchain_tools(
        self,
        verify_discovered: bool = True,
    ) -> list[StructuredTool]:
        """Discover MCP tools and expose them as async LangChain StructuredTool instances."""
        discovered = await self.list_tools()
        discovered_by_name = {item["name"]: item for item in discovered}

        if verify_discovered:
            missing = [name for name in REQUIRED_MCP_TOOLS if name not in discovered_by_name]
            if missing:
                raise RuntimeError(f"MCP server is missing required tools: {missing}")

        tools: list[StructuredTool] = []
        for tool_name in REQUIRED_MCP_TOOLS:
            meta = discovered_by_name.get(tool_name)
            if meta is None:
                continue
            schema = TOOL_ARG_SCHEMAS[tool_name]

            async def _run_tool(_name: str = tool_name, **kwargs: Any) -> str:
                try:
                    payload = await self.call_tool(_name, kwargs)
                    return json.dumps(payload, ensure_ascii=False)
                except McpToolExecutionError as exc:
                    return json.dumps(
                        {
                            "error": True,
                            "tool": _name,
                            "detail": exc.detail,
                        },
                        ensure_ascii=False,
                    )

            tools.append(
                StructuredTool.from_function(
                    coroutine=_run_tool,
                    name=tool_name,
                    description=meta["description"] or f"Invoke MCP tool {tool_name}.",
                    args_schema=schema,
                )
            )
        return tools
