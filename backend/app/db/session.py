from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.app.db.database import engine


def create_session_factory(async_engine: AsyncEngine | None = None) -> async_sessionmaker[AsyncSession]:
    """Create an async_sessionmaker bound to the given or default AsyncEngine."""
    resolved_engine = async_engine or engine
    return async_sessionmaker(
        bind=resolved_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


AsyncSessionLocal = create_session_factory()


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields an AsyncSession and ensures clean rollback/close."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
