from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx2
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from agent.main import create_agent_app
from agent.mcp_client import TwiggyMcpClient
from agent.profile import fetch_verified_profile
from agent.tests.test_graph_workflow import ScriptedChatModel
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app
from backend.app.models import Dish, Restaurant
from mcp_server.client import CommerceApiClient
from mcp_server.server import create_mcp_http_app, create_mcp_server


@pytest_asyncio.fixture
async def agent_api_env(tmp_path: Path):
    """Spin up Commerce API, MCP server, and Agent API wired together in-memory."""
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
                name="Dosa Express",
                city="Bengaluru",
                cuisine="South Indian",
                description="Crispy dosas.",
                lat=12.9716,
                lng=77.5946,
                rating=4.7,
                open_hours="08:00-23:00",
                is_open=True,
                price_band=1,
            )
        )
        session.add(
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
            )
        )
        await session.commit()

    commerce_app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    commerce_app.dependency_overrides[get_db] = _override_get_db
    commerce_transport = ASGITransport(app=commerce_app)
    commerce_client = CommerceApiClient(
        base_url="http://commerce-test",
        transport=commerce_transport,
    )
    mcp_app = create_mcp_http_app(create_mcp_server(commerce_client=commerce_client))

    async with AsyncClient(transport=commerce_transport, base_url="http://commerce-test") as client:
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
        return httpx2.AsyncClient(transport=httpx2.ASGITransport(app=mcp_app), **kwargs)

    model = ScriptedChatModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {"id": "t1", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}
                ],
            ),
            AIMessage(content="Added Masala Dosa (₹180) to your cart."),
        ]
    )

    agent_app = create_agent_app(
        model_factory=lambda: model,
        mcp_client_factory=lambda tok: TwiggyMcpClient(
            token=tok,
            mcp_url="http://mcp-test/mcp",
            httpx_client_factory=_httpx_factory,
        ),
        profile_fetcher=lambda tok: fetch_verified_profile(
            token=tok,
            commerce_base_url="http://commerce-test",
            transport=commerce_transport,
        ),
        checkpoint_db_path=str(tmp_path / "api_checkpoints.db"),
    )

    yield agent_app, mcp_app, token

    commerce_app.dependency_overrides.clear()
    await async_engine.dispose()


@pytest.mark.asyncio
async def test_agent_api_requires_auth_and_streams_sse_events(agent_api_env) -> None:
    """Verify /api/agent/chat/stream requires bearer auth and emits tool_call, state, message, done."""
    agent_app, mcp_app, token = agent_api_env

    async with mcp_app.router.lifespan_context(mcp_app):
        async with AsyncClient(transport=ASGITransport(app=agent_app), base_url="http://agent-test") as client:
            health = await client.get("/health")
            assert health.status_code == 200

            unauth = await client.post("/api/agent/chat", json={"message": "hi"})
            assert unauth.status_code == 401

            stream_res = await client.post(
                "/api/agent/chat/stream",
                headers={"Authorization": f"Bearer {token}"},
                json={"message": "Add Masala Dosa", "thread_id": "sse-thread-1"},
            )
            assert stream_res.status_code == 200
            assert stream_res.headers["content-type"].startswith("text/event-stream")

            events: list[tuple[str, dict]] = []
            current_event = None
            for line in stream_res.text.splitlines():
                if line.startswith("event: "):
                    current_event = line.removeprefix("event: ").strip()
                elif line.startswith("data: ") and current_event:
                    events.append((current_event, json.loads(line.removeprefix("data: "))))
                    current_event = None

            event_names = [name for name, _ in events]
            assert "tool_call" in event_names
            assert "state" in event_names
            assert "message" in event_names
            assert event_names[-1] == "done"

            tool_payload = next(data for name, data in events if name == "tool_call")
            assert tool_payload["tool"] == "add_to_cart"
            assert tool_payload["status"] == "success"
