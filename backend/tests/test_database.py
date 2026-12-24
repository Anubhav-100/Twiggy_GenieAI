import pytest
from sqlalchemy import text

from backend.app.core.config import Settings
from backend.app.db.database import (
    DEFAULT_SQLITE_URL,
    create_async_db_engine,
    get_database_url,
    get_engine_connect_args,
    normalize_database_url,
)


def test_default_database_url_uses_async_sqlite_in_development() -> None:
    """Verify development mode falls back to async SQLite when DATABASE_URL is empty."""
    settings = Settings(app_env="development", database_url="")
    assert get_database_url(settings) == DEFAULT_SQLITE_URL


def test_production_requires_database_url() -> None:
    """Verify production mode fails fast if DATABASE_URL is not configured."""
    settings = Settings(app_env="production", database_url="")
    with pytest.raises(ValueError, match="DATABASE_URL"):
        get_database_url(settings)


def test_normalize_database_urls() -> None:
    """Verify PostgreSQL and SQLite URLs are normalized to async drivers."""
    assert (
        normalize_database_url("postgres://user:pass@localhost:5432/twiggy")
        == "postgresql+asyncpg://user:pass@localhost:5432/twiggy"
    )
    assert (
        normalize_database_url("postgresql://user:pass@localhost:5432/twiggy")
        == "postgresql+asyncpg://user:pass@localhost:5432/twiggy"
    )
    assert (
        normalize_database_url("postgresql+asyncpg://user:pass@localhost:5432/twiggy")
        == "postgresql+asyncpg://user:pass@localhost:5432/twiggy"
    )
    assert normalize_database_url("sqlite:///./twiggy.db") == "sqlite+aiosqlite:///./twiggy.db"
    assert (
        normalize_database_url("sqlite+aiosqlite:///./twiggy.db")
        == "sqlite+aiosqlite:///./twiggy.db"
    )


@pytest.mark.asyncio
async def test_sqlite_async_connectivity() -> None:
    """Verify AsyncEngine creation and asynchronous SQL execution."""
    assert get_engine_connect_args("sqlite+aiosqlite:///:memory:") == {}
    assert get_engine_connect_args("postgresql+asyncpg://localhost/twiggy") == {}

    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    async with async_engine.connect() as conn:
        result = (await conn.execute(text("SELECT 1"))).scalar_one()
    assert result == 1
    await async_engine.dispose()
