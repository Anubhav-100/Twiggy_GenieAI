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
from agent.cart_manager import (
    apply_quantity_change_via_mcp,
    find_replacement_dish_via_mcp,
    interpret_cart_total,
    resolve_referenced_cart_item,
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
async def cart_memory_env():
    """Spin up isolated Commerce API + FastMCP app for multi-turn cart & memory tests."""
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
                name="Spice Route",
                city="Bengaluru",
                cuisine="North Indian",
                description="North Indian curries and breads.",
                lat=12.9716,
                lng=77.5946,
                rating=4.6,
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
                    name="Spicy Paneer Tikka",
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=4,
                    allergens=[],
                    price=240,
                    prep_minutes=15,
                    rating=4.6,
                ),
                Dish(
                    id="D0002",
                    restaurant_id="R001",
                    name="Mild Dal Makhani",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=1,
                    allergens=[],
                    price=200,
                    prep_minutes=12,
                    rating=4.8,
                ),
            ]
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
                    "budget": 600,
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
async def test_multi_turn_cart_modifications_and_contextual_references(cart_memory_env) -> None:
    """Verify 'make it two', contextual item resolution, replacement lookup, and total summary."""
    mcp_app, token, httpx_factory = cart_memory_env
    async with mcp_app.router.lifespan_context(mcp_app):
        async with TwiggyMcpClient(
            token=token,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        ) as mcp_client:
            cart_1 = await mcp_client.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
            assert cart_1["subtotal"] == 240

            # "make it two" -> resolves 'it' to D0001 and adds delta=1
            c_qty = extract_constraints("make it two", profile={"diet": "veg"})
            ref_item = resolve_referenced_cart_item("make it two", cart_1)
            assert ref_item is not None
            assert ref_item["dish_id"] == "D0001"
            assert c_qty.quantity == 2

            cart_2 = await apply_quantity_change_via_mcp(mcp_client, ref_item["dish_id"], 2)
            assert cart_2["items"][0]["quantity"] == 2
            assert cart_2["subtotal"] == 480
            assert "Subtotal: ₹480" in interpret_cart_total(cart_2)

            # "replace the paneer with something less spicy"
            c_swap = extract_constraints(
                "replace the paneer with something less spicy",
                profile={"diet": "veg", "city": "Bengaluru"},
            )
            paneer_item = resolve_referenced_cart_item("replace the paneer with something less spicy", cart_2)
            assert paneer_item is not None
            assert paneer_item["dish_id"] == "D0001"

            replacement = await find_replacement_dish_via_mcp(
                mcp_client=mcp_client,
                restaurant_id="R001",
                current_item=paneer_item,
                constraints=c_swap,
            )
            assert replacement is not None
            assert replacement["id"] == "D0002"
            assert replacement["spice_level"] < 4


@pytest.mark.asyncio
async def test_multi_turn_langgraph_thread_memory_with_mcp_tools(
    cart_memory_env, tmp_path: Path
) -> None:
    """Verify multi-turn LangGraph execution persists cart & conversation across thread_id."""
    mcp_app, token, httpx_factory = cart_memory_env
    db_file = str(tmp_path / "agent_memory.db")

    async with mcp_app.router.lifespan_context(mcp_app):
        async with TwiggyMcpClient(
            token=token,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=httpx_factory,
        ) as mcp_client:
            tools = await mcp_client.build_langchain_tools()
            model = ScriptedChatModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"id": "c1", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}
                        ],
                    ),
                    AIMessage(content="Added 1x Spicy Paneer Tikka (₹240) to your cart."),
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"id": "c2", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}
                        ],
                    ),
                    AIMessage(content="Updated Spicy Paneer Tikka to 2x. Subtotal is ₹480."),
                ]
            )

            async with create_async_checkpointer(db_file) as checkpointer:
                graph = build_genie_graph(model=model, tools=tools, checkpointer=checkpointer)
                config = {"configurable": {"thread_id": "user-thread-42"}}

                r1 = await graph.ainvoke(
                    {
                        "messages": [HumanMessage(content="Add Spicy Paneer Tikka")],
                        "user_profile": {"city": "Bengaluru", "diet": "veg", "allergens": []},
                    },
                    config=config,
                )
                assert r1["cart_summary"]["subtotal"] == 240

                r2 = await graph.ainvoke(
                    {"messages": [HumanMessage(content="Make it two")]},
                    config=config,
                )
                assert r2["cart_summary"]["items"][0]["quantity"] == 2
                assert r2["cart_summary"]["subtotal"] == 480
