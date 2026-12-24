from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from backend.app.core.config import Settings, get_settings

DEFAULT_SQLITE_URL = "sqlite+aiosqlite:///./twiggy.db"


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL and SQLite URLs to use async drivers."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+asyncpg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+asyncpg://" + cleaned[len("postgresql://") :]
    if cleaned.startswith("sqlite://"):
        return "sqlite+aiosqlite://" + cleaned[len("sqlite://") :]
    return cleaned


def get_database_url(settings: Settings | None = None) -> str:
    """Resolve the database URL from settings, falling back to async SQLite outside production."""
    resolved = settings or get_settings()
    if resolved.database_url.strip():
        return normalize_database_url(resolved.database_url)
    if resolved.app_env == "production":
        raise ValueError("DATABASE_URL must be configured in production.")
    return DEFAULT_SQLITE_URL


def get_engine_connect_args(database_url: str) -> dict[str, Any]:
    """Return driver-specific connection arguments for SQLAlchemy create_async_engine."""
    _ = database_url
    return {}


def get_engine_pool_kwargs(database_url: str) -> dict[str, Any]:
    """Return pool configuration kwargs appropriate for the database backend."""
    if database_url.startswith("sqlite"):
        return {}
    return {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_recycle": 1800,
    }


def create_async_db_engine(database_url: str | None = None) -> AsyncEngine:
    """Create a configured SQLAlchemy AsyncEngine for the given or configured database URL."""
    url = normalize_database_url(database_url) if database_url else get_database_url()
    connect_args = get_engine_connect_args(url)
    pool_kwargs = get_engine_pool_kwargs(url)
    return create_async_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        **pool_kwargs,
    )


engine: AsyncEngine = create_async_db_engine()


async def dispose_db_engine(async_engine: AsyncEngine | None = None) -> None:
    """Dispose the given or default AsyncEngine to release pooled connections."""
    await (async_engine or engine).dispose()
