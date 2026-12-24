from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx2
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app
from backend.app.models import Dish, Restaurant
from agent.mcp_client import REQUIRED_MCP_TOOLS, McpToolExecutionError, TwiggyMcpClient
from mcp_server.client import CommerceApiClient
from mcp_server.server import create_mcp_http_app, create_mcp_server


@pytest_asyncio.fixture
async def mcp_agent_env():
    """Spin up isolated Commerce API + FastMCP ASGI app for agent MCP client tests."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = create_session_factory(async_engine)
    async with session_factory() as session:
        session.add(
            Restaurant(
                id="R001",
                name="Dosa Corner",
                city="Bengaluru",
                cuisine="South Indian",
                description="Authentic South Indian tiffin.",
                lat=12.9716,
                lng=77.5946,
                rating=4.6,
                open_hours="08:00-23:00",
                is_open=True,
                price_band=1,
            )
        )
        session.add_all(
            [
                Dish(
                    id="D0001",
                    restaurant_id="R001",
                    name="Masala Dosa",
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=2,
                    allergens=[],
                    price=180,
                    prep_minutes=12,
                    rating=4.7,
                ),
                Dish(
                    id="D0002",
                    restaurant_id="R001",
                    name="Peanut Chutney Idli",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=1,
                    allergens=["peanut"],
                    price=120,
                    prep_minutes=10,
                    rating=4.5,
                ),
            ]
        )
        await session.commit()

    commerce_app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    commerce_app.dependency_overrides[get_db] = _override_get_db
    commerce_client = CommerceApiClient(
        base_url="http://commerce-test",
        transport=ASGITransport(app=commerce_app),
    )
    mcp_server = create_mcp_server(commerce_client=commerce_client)
    mcp_app = create_mcp_http_app(mcp_server)

    async with AsyncClient(
        transport=ASGITransport(app=commerce_app),
        base_url="http://commerce-test",
    ) as client:
        res = await client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "city": "Bengaluru",
                    "budget": 500,
                }
            },
        )
        assert res.status_code == 200
        token = res.json()["token"]

    def _httpx_factory(**kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            **kwargs,
        )

    yield mcp_app, token, _httpx_factory

    commerce_app.dependency_overrides.clear()
    await async_engine.dispose()


@pytest.mark.asyncio
async def test_mcp_client_discovers_all_tools_and_invokes_async(mcp_agent_env) -> None:
    """Verify TwiggyMcpClient connects via Streamable HTTP, lists 8 tools, and calls them."""
    mcp_app, token, httpx_factory = mcp_agent_env
    async with mcp_app.router.lifespan_context(mcp_app):
        async with TwiggyMcpClient(
            token=token,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        ) as mcp_client:
            tools = await mcp_client.build_langchain_tools()
            assert tuple(t.name for t in tools) == REQUIRED_MCP_TOOLS

            by_name = {t.name: t for t in tools}
            search_raw = await by_name["search_restaurants"].ainvoke({"city": "Bengaluru"})
            search_data = json.loads(search_raw)
            assert search_data["total"] == 1
            assert search_data["restaurants"][0]["id"] == "R001"

            cart_raw = await by_name["add_to_cart"].ainvoke({"dish_id": "D0001", "quantity": 1})
            cart_data = json.loads(cart_raw)
            assert cart_data["subtotal"] == 180


@pytest.mark.asyncio
async def test_mcp_client_handles_tool_errors_and_bad_tokens(mcp_agent_env) -> None:
    """Verify allergen rejection returns structured error in LangChain tools and bad token fails."""
    mcp_app, token, httpx_factory = mcp_agent_env
    async with mcp_app.router.lifespan_context(mcp_app):
        async with TwiggyMcpClient(
            token=token,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        ) as mcp_client:
            with pytest.raises(McpToolExecutionError):
                await mcp_client.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1})

            tools = await mcp_client.build_langchain_tools()
            add_tool = next(t for t in tools if t.name == "add_to_cart")
            err_payload = json.loads(await add_tool.ainvoke({"dish_id": "D0002", "quantity": 1}))
            assert err_payload["error"] is True
            assert err_payload["tool"] == "add_to_cart"
            assert "allergens" in err_payload["detail"].lower()

        bad_client = TwiggyMcpClient(
            token="invalid-token",
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        )
        with pytest.raises(Exception):
            await bad_client.list_tools()
