from __future__ import annotations

import uvicorn
from fastmcp import FastMCP
from starlette.middleware import Middleware

from mcp_server.auth.bearer import BearerAuthMiddleware
from mcp_server.client import CommerceApiClient
from mcp_server.tools.commerce import register_commerce_tools


def create_mcp_server(commerce_client: CommerceApiClient | None = None) -> FastMCP:
    """Create and configure the Twiggy Genie FastMCP server with the 8 commerce tools."""
    mcp = FastMCP(
        name="Twiggy Genie MCP Server",
        instructions=(
            "Authenticated food-commerce MCP server. All operations run on behalf of the "
            "bearer-authenticated user and enforce backend diet, allergen, and confirmation rules."
        ),
    )
    client = commerce_client or CommerceApiClient()
    register_commerce_tools(mcp, client)
    return mcp


def create_mcp_http_app(mcp_server: FastMCP | None = None, path: str = "/mcp"):
    """Create the Streamable HTTP ASGI app mounted at `path` with bearer authentication."""
    server = mcp_server or create_mcp_server()
    return server.http_app(
        path=path,
        transport="streamable-http",
        stateless_http=True,
        middleware=[Middleware(BearerAuthMiddleware)],
    )


mcp = create_mcp_server()
app = create_mcp_http_app(mcp)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
