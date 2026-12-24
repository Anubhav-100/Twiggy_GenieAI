from __future__ import annotations

from collections.abc import AsyncIterator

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


@pytest_asyncio.fixture
async def async_db_session_factory():
    """Provide an isolated in-memory async SQLite session factory seeded with test catalog data."""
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
        session.add_all(
            [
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
                ),
                Restaurant(
                    id="R002",
                    name="Closed Bites 2",
                    city="Bengaluru",
                    cuisine="North Indian",
                    description="Currently closed.",
                    lat=12.9816,
                    lng=77.6046,
                    rating=4.2,
                    open_hours="10:00-23:00",
                    is_open=False,
                    price_band=1,
                ),
                Restaurant(
                    id="R003",
                    name="Royal Point 3",
                    city="Delhi",
                    cuisine="Chinese",
                    description="Chinese favourites in Delhi.",
                    lat=28.5804,
                    lng=77.20297,
                    rating=4.1,
                    open_hours="10:00-23:00",
                    is_open=True,
                    price_band=3,
                ),
            ]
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
                Dish(
                    id="D0003",
                    restaurant_id="R001",
                    name="Egg Bhurji",
                    veg_type="egg",
                    jain_friendly=False,
                    spice_level=3,
                    allergens=["egg"],
                    price=220,
                    prep_minutes=12,
                    rating=4.3,
                ),
                Dish(
                    id="D0004",
                    restaurant_id="R001",
                    name="Chettinad Chicken",
                    veg_type="nonveg",
                    jain_friendly=False,
                    spice_level=4,
                    allergens=[],
                    price=350,
                    prep_minutes=20,
                    rating=4.4,
                ),
                Dish(
                    id="D0005",
                    restaurant_id="R001",
                    name="Peanut Chutney Dosa",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=2,
                    allergens=["peanut"],
                    price=180,
                    prep_minutes=12,
                    rating=4.5,
                ),
                Dish(
                    id="D0006",
                    restaurant_id="R001",
                    name="Grand Feast Platter",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=1,
                    allergens=[],
                    price=2200,
                    prep_minutes=25,
                    rating=4.9,
                ),
                Dish(
                    id="D0007",
                    restaurant_id="R002",
                    name="Closed Paneer Tikka",
                    veg_type="veg",
                    jain_friendly=True,
                    spice_level=2,
                    allergens=["dairy"],
                    price=260,
                    prep_minutes=15,
                    rating=4.2,
                ),
                Dish(
                    id="D0008",
                    restaurant_id="R003",
                    name="Veg Hakka Noodles",
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=2,
                    allergens=["gluten"],
                    price=240,
                    prep_minutes=15,
                    rating=4.1,
                ),
            ]
        )
        await session.commit()

    yield session_factory
    await async_engine.dispose()


@pytest_asyncio.fixture
async def async_client(async_db_session_factory) -> AsyncIterator[AsyncClient]:
    """Provide an httpx.AsyncClient wired to the FastAPI app with isolated async DB."""
    app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with async_db_session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
