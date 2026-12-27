from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from agent.main import create_agent_app
from backend.app.core.config import get_settings
from backend.app.db.database import dispose_db_engine
from backend.app.main import create_app as create_backend_app
from mcp_server.server import create_mcp_http_app


def create_gateway_app() -> FastAPI:
    """Create a single unified ASGI app serving Backend, MCP (/mcp), Agent, and Frontend."""
    backend_app = create_backend_app()
    agent_app = create_agent_app()
    mcp_app = create_mcp_http_app(path="/")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_app.router.lifespan_context(mcp_app):
            yield
        await dispose_db_engine()

    gateway = FastAPI(
        title="Twiggy Genie Unified App",
        version="0.1.0",
        lifespan=lifespan,
    )
    settings = get_settings()
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    gateway.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Copy REST routes from backend and agent onto the unified gateway
    for route in backend_app.routes:
        if getattr(route, "path", "") != "/openapi.json":
            gateway.router.routes.append(route)
    for route in agent_app.routes:
        if getattr(route, "path", "") not in {"/health", "/openapi.json"}:
            gateway.router.routes.append(route)

    # Mount FastMCP Streamable HTTP app at root so its internal /mcp route stays at /mcp
    gateway.mount("/mcp", mcp_app)

    # Serve built React frontend if present
    dist_dir = Path("frontend/dist")
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            gateway.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @gateway.get("/", include_in_schema=False)
        async def serve_index() -> FileResponse:
            return FileResponse(dist_dir / "index.html")

    return gateway


app = create_gateway_app()
