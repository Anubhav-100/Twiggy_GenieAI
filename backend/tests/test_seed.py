import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import selectinload

import backend.app.models  # noqa: F401
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.seed import (
    DEFAULT_DATASET_DIR,
    seed_database,
    seed_dishes,
    seed_restaurants,
    validate_dataset,
)
from backend.app.db.session import create_session_factory
from backend.app.models import Dish, Restaurant


async def _create_test_session_factory():
    """Create an isolated in-memory async SQLite engine with foreign keys enabled."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    return async_engine, create_session_factory(async_engine)


def test_validate_dataset_parity_and_counts() -> None:
    """Verify JSON/CSV parity, IDs, and relationships for the supplied dataset."""
    restaurants, dishes = validate_dataset(DEFAULT_DATASET_DIR)
    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert restaurants[0].id == "R001"
    assert restaurants[-1].id == "R120"
    assert dishes[0].id == "D0001"
    assert dishes[-1].id == "D3000"


@pytest.mark.asyncio
async def test_seed_restaurants_and_dishes_individually() -> None:
    """Verify async restaurant and dish loading preserves IDs and relationships."""
    restaurants, dishes = validate_dataset(DEFAULT_DATASET_DIR)
    async_engine, session_factory = await _create_test_session_factory()

    try:
        async with session_factory() as session:
            inserted_restaurants = await seed_restaurants(session, restaurants)
            inserted_dishes = await seed_dishes(session, dishes)
            await session.commit()

            assert inserted_restaurants == 120
            assert inserted_dishes == 3000

            r001 = (
                await session.execute(
                    select(Restaurant)
                    .options(selectinload(Restaurant.dishes))
                    .where(Restaurant.id == "R001")
                )
            ).scalar_one()
            assert len(r001.dishes) == 25
    finally:
        await async_engine.dispose()


@pytest.mark.asyncio
async def test_idempotent_seed_database_repeated_runs() -> None:
    """Verify repeated seed_database runs do not duplicate restaurants or dishes."""
    async_engine, session_factory = await _create_test_session_factory()

    try:
        async with session_factory() as session:
            first_run = await seed_database(session, DEFAULT_DATASET_DIR)
            assert first_run.restaurants_inserted == 120
            assert first_run.dishes_inserted == 3000
            assert first_run.total_restaurants == 120
            assert first_run.total_dishes == 3000

        async with session_factory() as session:
            second_run = await seed_database(session, DEFAULT_DATASET_DIR)
            assert second_run.restaurants_inserted == 0
            assert second_run.dishes_inserted == 0
            assert second_run.total_restaurants == 120
            assert second_run.total_dishes == 3000

            dish_count = (await session.execute(select(func.count(Dish.id)))).scalar_one()
            assert dish_count == 3000
    finally:
        await async_engine.dispose()
