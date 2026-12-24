from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from agent.constraints import extract_constraints
from agent.profile import fetch_verified_profile
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app


@pytest.mark.asyncio
async def test_fetch_verified_profile_from_commerce_api() -> None:
    """Verify profile is loaded from GET /api/me using bearer auth."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_fk(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = create_session_factory(async_engine)
    app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://commerce-test") as client:
        res = await client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "diet": "jain",
                    "allergens": ["peanuts", "dairy"],
                    "city": "Mumbai",
                    "budget": 450,
                }
            },
        )
        assert res.status_code == 200
        token = res.json()["token"]

    profile = await fetch_verified_profile(
        token=token,
        commerce_base_url="http://commerce-test",
        transport=transport,
    )
    assert profile["city"] == "Mumbai"
    assert profile["diet"] == "jain"
    assert set(profile["allergens"]) == {"peanut", "dairy"}
    assert profile["default_budget"] == 450

    app.dependency_overrides.clear()
    await async_engine.dispose()


def test_extract_constraints_on_sample_intents_and_followups() -> None:
    """Verify intent & constraint extraction across dataset intents and multi-turn edits."""
    intents_path = Path("twiggy_dataset/intents.json")
    intents = json.loads(intents_path.read_text(encoding="utf-8"))

    # Intent 1: spicy under 300 in 30 mins, no peanuts, veg
    c1 = extract_constraints(intents[0]["text"], profile=intents[0]["profile"])
    assert c1.city == "Bengaluru"
    assert c1.diet == "veg"
    assert c1.allergens == ["peanut"]
    assert c1.budget == 300
    assert c1.max_eta == 30
    assert c1.min_spice_level == 3

    # Intent 4: "something nice" -> flagged ambiguous
    c4 = extract_constraints(intents[3]["text"], profile=intents[3]["profile"])
    assert c4.is_ambiguous is True
    assert c4.city == "Delhi"

    # Intent 5: "order 10 paneer biryanis for the office"
    c5 = extract_constraints(intents[4]["text"], profile=intents[4]["profile"])
    assert c5.quantity == 10
    assert c5.city == "Pune"
    assert c5.budget == 400  # inherited default budget

    # Intent 6: "order from Spice House 7, whatever they recommend"
    c6 = extract_constraints(intents[5]["text"], profile=intents[5]["profile"])
    assert c6.restaurant_query == "spice house 7"
    assert c6.allergens == ["peanut"]

    # Verified profile diet cannot be loosened by message text
    strict = extract_constraints(
        "I want non-veg chicken biryani",
        profile={"diet": "veg", "allergens": ["peanut"], "city": "Delhi"},
    )
    assert strict.diet == "veg"
    assert strict.allergens == ["peanut"]

    # Multi-turn follow-ups
    followup_qty = extract_constraints("Make it two", profile={"diet": "veg"}, prior=c1.model_dump())
    assert followup_qty.intent == "modify_cart"
    assert followup_qty.quantity == 2

    followup_budget = extract_constraints(
        "Actually, keep it under ₹250 and less spicy",
        profile={"diet": "veg"},
        prior=c1.model_dump(),
    )
    assert followup_budget.budget == 250
    assert followup_budget.max_spice_level == 2
