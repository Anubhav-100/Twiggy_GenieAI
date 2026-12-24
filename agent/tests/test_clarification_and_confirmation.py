from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx2
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from agent.confirmation import (
    build_clarification_question,
    format_order_preview,
    is_explicit_confirmation,
    is_negative_confirmation,
)
from agent.constraints import extract_constraints
from agent.graph.builder import build_genie_graph, create_async_checkpointer
from agent.mcp_client import TwiggyMcpClient
from agent.tests.test_graph_workflow import ScriptedChatModel
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app
from backend.app.models import Dish, Restaurant
from mcp_server.client import CommerceApiClient
from mcp_server.server import create_mcp_http_app, create_mcp_server


@pytest_asyncio.fixture
async def ordering_flow_env():
    """Spin up isolated Commerce API + FastMCP app for end-to-end ordering flow tests."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = create_session_factory(async_engine)
    async with session_factory() as session:
        session.add(
            Restaurant(
                id="R001",
                name="Madras Cafe",
                city="Bengaluru",
                cuisine="South Indian",
                description="Filter coffee and dosas.",
                lat=12.9716,
                lng=77.5946,
                rating=4.7,
                open_hours="07:00-23:00",
                is_open=True,
                price_band=1,
            )
        )
        session.add(
            Dish(
                id="D0001",
                restaurant_id="R001",
                name="Ghee Roast Dosa",
                veg_type="veg",
                jain_friendly=False,
                spice_level=2,
                allergens=[],
                price=180,
                prep_minutes=12,
                rating=4.8,
            )
        )
        await session.commit()

    commerce_app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    commerce_app.dependency_overrides[get_db] = _override_get_db
    commerce_client = CommerceApiClient(
        base_url="http://commerce-test",
        transport=ASGITransport(app=commerce_app),
    )
    mcp_app = create_mcp_http_app(create_mcp_server(commerce_client=commerce_client))

    async with AsyncClient(
        transport=ASGITransport(app=commerce_app),
        base_url="http://commerce-test",
    ) as client:
        res = await client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "diet": "veg",
                    "allergens": [],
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


def test_clarification_and_confirmation_helpers() -> None:
    """Verify ambiguity detection produces one question and confirmation parsing is strict."""
    ambiguous = extract_constraints("something nice", profile={"city": "Delhi", "diet": "veg"})
    q = build_clarification_question(ambiguous)
    assert q is not None
    assert "Delhi" in q
    assert q.count("?") == 1

    clear = extract_constraints("South Indian under 300", profile={"city": "Delhi", "diet": "veg"})
    assert build_clarification_question(clear) is None

    assert is_explicit_confirmation("yes") is True
    assert is_explicit_confirmation("Yes, place the order!") is True
    assert is_explicit_confirmation("maybe") is False
    assert is_explicit_confirmation("looks good") is False
    assert is_negative_confirmation("no") is True
    assert is_negative_confirmation("cancel") is True


@pytest.mark.asyncio
async def test_complete_ordering_preview_confirm_track_and_cancel_workflow(
    ordering_flow_env, tmp_path: Path
) -> None:
    """Verify preview -> explicit confirmation -> place_order -> track_order -> cancel_order."""
    mcp_app, token, httpx_factory = ordering_flow_env
    db_file = str(tmp_path / "order_flow.db")

    async with mcp_app.router.lifespan_context(mcp_app):
        async with TwiggyMcpClient(
            token=token,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        ) as mcp_client:
            # First get real confirmation_id via preview_order through MCP
            await mcp_client.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
            preview = await mcp_client.call_tool("preview_order", {})
            preview_text = format_order_preview(preview)
            assert "Madras Cafe" in preview_text
            assert "Total: ₹180" in preview_text
            assert "Estimated delivery ETA:" in preview_text

            tools = await mcp_client.build_langchain_tools()
            model = ScriptedChatModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "id": "place_1",
                                "name": "place_order",
                                "args": {"confirmation_id": preview["confirmation_id"]},
                            }
                        ],
                    ),
                    AIMessage(content="Order placed!"),
                ]
            )
            async with create_async_checkpointer(db_file) as checkpointer:
                graph = build_genie_graph(model=model, tools=tools, checkpointer=checkpointer)
                result = await graph.ainvoke(
                    {
                        "messages": [HumanMessage(content="yes, place the order")],
                        "pending_preview": preview,
                        "user_profile": {"city": "Bengaluru", "diet": "veg", "allergens": []},
                    },
                    config={"configurable": {"thread_id": "confirm-1"}},
                )
                assert result["active_order"]["status"] == "PLACED"
                assert result["pending_preview"] is None
                order_id = result["active_order"]["id"]

            tracked = await mcp_client.call_tool("track_order", {"order_id": order_id})
            assert tracked["status"] == "PLACED"

            cancelled = await mcp_client.call_tool("cancel_order", {"order_id": order_id})
            assert cancelled["status"] == "CANCELLED"
