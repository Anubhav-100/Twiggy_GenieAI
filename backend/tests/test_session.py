from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db import session as session_module
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory, get_db


@pytest.mark.asyncio
async def test_create_session_factory_and_query() -> None:
    """Verify async_sessionmaker creates working AsyncSession instances."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    factory = create_session_factory(async_engine)

    async with factory() as session:
        assert isinstance(session, AsyncSession)
        result = (await session.execute(text("SELECT 1"))).scalar_one()
        assert result == 1

    await async_engine.dispose()


@pytest.mark.asyncio
async def test_get_db_yields_session_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify get_db yields an AsyncSession and closes cleanly."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    test_factory = create_session_factory(async_engine)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", test_factory)

    agen = get_db()
    db_session = await anext(agen)
    assert isinstance(db_session, AsyncSession)
    result = (await db_session.execute(text("SELECT 42"))).scalar_one()
    assert result == 42

    with pytest.raises(StopAsyncIteration):
        await anext(agen)

    await async_engine.dispose()


@pytest.mark.asyncio
async def test_get_db_rolls_back_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify get_db rolls back the AsyncSession when an exception occurs."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    test_factory = create_session_factory(async_engine)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", test_factory)

    agen = get_db()
    db_session = await anext(agen)
    rollback_spy = AsyncMock(wraps=db_session.rollback)
    monkeypatch.setattr(db_session, "rollback", rollback_spy)

    with pytest.raises(RuntimeError, match="boom"):
        await agen.athrow(RuntimeError("boom"))

    rollback_spy.assert_awaited_once()
    await async_engine.dispose()
