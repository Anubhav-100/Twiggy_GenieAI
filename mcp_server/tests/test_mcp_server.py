from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx
import httpx2
import pytest
import pytest_asyncio
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app
from backend.app.models import Dish, Restaurant
from mcp_server.client import CommerceApiClient
from mcp_server.server import create_mcp_http_app, create_mcp_server

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _extract_payload(call_result) -> dict:
    if getattr(call_result, "structured_content", None):
        return call_result.structured_content
    return json.loads(call_result.content[0].text)


@pytest_asyncio.fixture
async def mcp_test_env():
    """Spin up isolated Commerce API + FastMCP Streamable HTTP ASGI app."""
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
                name="Chaat Hub 1",
                city="Bengaluru",
                cuisine="South Indian",
                description="South Indian favourites in Bengaluru.",
                lat=12.9716,
                lng=77.5946,
                rating=4.7,
                open_hours="10:00-23:00",
                is_open=True,
                price_band=2,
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
                    price=200,
                    prep_minutes=15,
                    rating=4.6,
                ),
                Dish(
                    id="D0002",
                    restaurant_id="R001",
                    name="Jain Idli Sambar",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=1,
                    allergens=[],
                    price=150,
                    prep_minutes=10,
                    rating=4.8,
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

    yield commerce_app, mcp_app

    commerce_app.dependency_overrides.clear()
    await async_engine.dispose()


def _make_mcp_client(mcp_app, token: str) -> Client:
    def _httpx_factory(**kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            **kwargs,
        )

    transport = StreamableHttpTransport(
        url="http://mcp-test/mcp",
        headers={"Authorization": f"Bearer {token}"},
        httpx_client_factory=_httpx_factory,
    )
    return Client(transport)


async def _create_eval_token(commerce_app, diet: str = "veg") -> str:
    async with AsyncClient(
        transport=ASGITransport(app=commerce_app),
        base_url="http://commerce-test",
    ) as client:
        res = await client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "diet": diet,
                    "allergens": [],
                    "city": "Bengaluru",
                    "budget": 500,
                }
            },
        )
        assert res.status_code == 200
        return res.json()["token"]


@pytest.mark.asyncio
async def test_mcp_rejects_missing_and_invalid_bearer_tokens(mcp_test_env) -> None:
    """Verify /mcp rejects missing or invalid bearer tokens with 401 Unauthorized."""
    _, mcp_app = mcp_test_env
    async with AsyncClient(
        transport=ASGITransport(app=mcp_app),
        base_url="http://mcp-test",
    ) as client:
        no_auth = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert no_auth.status_code == 401

        bad_auth = await client.post(
            "/mcp",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert bad_auth.status_code == 401


@pytest.mark.asyncio
async def test_mcp_all_eight_tools_and_security_flow(mcp_test_env) -> None:
    """Verify tool discovery, all 8 tools over Streamable HTTP, confirmation security, and isolation."""
    commerce_app, mcp_app = mcp_test_env
    token_a = await _create_eval_token(commerce_app, diet="veg")
    token_b = await _create_eval_token(commerce_app, diet="veg")

    async with mcp_app.router.lifespan_context(mcp_app):
        async with _make_mcp_client(mcp_app, token_a) as client_a:
            tools = await client_a.list_tools()
            assert {t.name for t in tools} == EXPECTED_TOOLS

            search_res = _extract_payload(
                await client_a.call_tool("search_restaurants", {"city": "Bengaluru"})
            )
            assert search_res["total"] == 1
            assert search_res["restaurants"][0]["id"] == "R001"

            menu_res = _extract_payload(
                await client_a.call_tool("get_menu", {"restaurant_id": "R001", "jain_friendly": True})
            )
            assert [d["id"] for d in menu_res["dishes"]] == ["D0002"]

            cart_res = _extract_payload(
                await client_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 2})
            )
            assert cart_res["subtotal"] == 400

            view_res = _extract_payload(await client_a.call_tool("view_cart", {}))
            assert view_res["subtotal"] == 400

            preview_res = _extract_payload(await client_a.call_tool("preview_order", {}))
            conf_id = preview_res["confirmation_id"]
            assert preview_res["total"] == 400

            # Invalid confirmation ID rejected
            with pytest.raises(ToolError):
                await client_a.call_tool("place_order", {"confirmation_id": "conf_fake"})

            # Valid placement succeeds
            order_res = _extract_payload(
                await client_a.call_tool("place_order", {"confirmation_id": conf_id})
            )
            order_id = order_res["id"]
            assert order_res["status"] == "PLACED"

            # Replay rejected
            with pytest.raises(ToolError):
                await client_a.call_tool("place_order", {"confirmation_id": conf_id})

            track_res = _extract_payload(await client_a.call_tool("track_order", {"order_id": order_id}))
            assert track_res["status"] == "PLACED"

            # User B cannot access User A's order or cart
            async with _make_mcp_client(mcp_app, token_b) as client_b:
                cart_b = _extract_payload(await client_b.call_tool("view_cart", {}))
                assert cart_b["items"] == []

                with pytest.raises(ToolError):
                    await client_b.call_tool("track_order", {"order_id": order_id})

                with pytest.raises(ToolError):
                    await client_b.call_tool("cancel_order", {"order_id": order_id})

            cancel_res = _extract_payload(
                await client_a.call_tool("cancel_order", {"order_id": order_id})
            )
            assert cancel_res["status"] == "CANCELLED"
