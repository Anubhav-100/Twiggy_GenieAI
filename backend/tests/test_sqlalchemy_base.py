import pytest
from sqlalchemy import String, select
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from backend.app.db.base import NAMING_CONVENTION, Base
from backend.app.db.database import (
    create_async_db_engine,
    dispose_db_engine,
    get_engine_pool_kwargs,
)
from backend.app.db.session import create_session_factory


class _SampleItem(Base):
    __tablename__ = "sample_items_test"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


def test_base_configuration() -> None:
    """Verify Base uses AsyncAttrs, DeclarativeBase, and deterministic naming conventions."""
    assert issubclass(Base, AsyncAttrs)
    assert issubclass(Base, DeclarativeBase)
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_engine_pool_kwargs_by_backend() -> None:
    """Verify pool kwargs are applied for PostgreSQL and omitted for SQLite."""
    assert get_engine_pool_kwargs("sqlite+aiosqlite:///./twiggy.db") == {}
    assert get_engine_pool_kwargs("postgresql+asyncpg://localhost/twiggy") == {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_recycle": 1800,
    }


@pytest.mark.asyncio
async def test_base_model_async_roundtrip_and_dispose() -> None:
    """Verify a declarative model inheriting Base can persist and query asynchronously."""
    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=[_SampleItem.__table__])

    session_factory = create_session_factory(async_engine)
    async with session_factory() as session:
        session.add(_SampleItem(name="masala-dosa"))
        await session.commit()

        row = (
            await session.execute(select(_SampleItem).where(_SampleItem.name == "masala-dosa"))
        ).scalar_one()
        assert row.name == "masala-dosa"

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all, tables=[_SampleItem.__table__])

    await dispose_db_engine(async_engine)
