from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

import backend.app.models  # noqa: F401
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.session import create_session_factory
from backend.app.models import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
    UserProfile,
)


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


@pytest.mark.asyncio
async def test_user_profile_restaurant_dish_cart_order_relationships() -> None:
    """Verify async persistence and relationships across all core commerce models."""
    async_engine, session_factory = await _create_test_session_factory()

    try:
        async with session_factory() as session:
            user = User(email="genie.tester@example.com", password_hash="hashed")
            user.profile = UserProfile(
                city="Bengaluru",
                address="Indiranagar 100ft Rd",
                lat=12.9784,
                lng=77.6408,
                diet="veg",
                allergens=["peanuts"],
                default_budget=500,
            )

            restaurant = Restaurant(
                id="R001",
                name="Dosa Corner 1",
                city="Bengaluru",
                cuisine="South Indian",
                description="Crispy dosas.",
                lat=12.9716,
                lng=77.5946,
                rating=4.5,
                open_hours="08:00-22:00",
                is_open=True,
                price_band=2,
            )
            dish = Dish(
                id="D0001",
                restaurant=restaurant,
                name="Masala Dosa",
                veg_type="veg",
                jain_friendly=False,
                spice_level=2,
                allergens=[],
                price=140,
                prep_minutes=15,
                rating=4.6,
            )

            session.add_all([user, restaurant, dish])
            await session.flush()

            cart = Cart(user=user, restaurant=restaurant, status="ACTIVE")
            cart_item = CartItem(cart=cart, dish=dish, quantity=2, unit_price_snapshot=140)
            session.add_all([cart, cart_item])
            await session.flush()

            confirmation = OrderConfirmation(
                id="conf_test_123",
                user=user,
                cart=cart,
                cart_fingerprint="fp_v1",
                total_snapshot=280,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            )
            order = Order(
                user=user,
                restaurant=restaurant,
                status="PLACED",
                subtotal=280,
                delivery_fee=0,
                tax=0,
                total=280,
                delivery_address="Indiranagar 100ft Rd",
                delivery_lat=12.9784,
                delivery_lng=77.6408,
                eta_minutes=25,
            )
            order_item = OrderItem(
                order=order,
                dish=dish,
                dish_name_snapshot="Masala Dosa",
                unit_price_snapshot=140,
                quantity=2,
            )
            session.add_all([confirmation, order, order_item])
            await session.commit()

        async with session_factory() as session:
            loaded_user = (
                await session.execute(
                    select(User)
                    .options(
                        selectinload(User.profile),
                        selectinload(User.carts).selectinload(Cart.items),
                        selectinload(User.orders).selectinload(Order.items),
                        selectinload(User.confirmations),
                    )
                    .where(User.email == "genie.tester@example.com")
                )
            ).scalar_one()

            assert loaded_user.profile is not None
            assert loaded_user.profile.city == "Bengaluru"
            assert loaded_user.profile.allergens == ["peanuts"]
            assert len(loaded_user.carts) == 1
            assert loaded_user.carts[0].items[0].dish_id == "D0001"
            assert loaded_user.carts[0].items[0].quantity == 2
            assert len(loaded_user.orders) == 1
            assert loaded_user.orders[0].items[0].dish_name_snapshot == "Masala Dosa"
            assert len(loaded_user.confirmations) == 1
            assert loaded_user.confirmations[0].id == "conf_test_123"

            loaded_restaurant = (
                await session.execute(
                    select(Restaurant)
                    .options(selectinload(Restaurant.dishes))
                    .where(Restaurant.id == "R001")
                )
            ).scalar_one()
            assert len(loaded_restaurant.dishes) == 1
            assert loaded_restaurant.dishes[0].id == "D0001"
    finally:
        await async_engine.dispose()


@pytest.mark.asyncio
async def test_foreign_key_and_unique_constraints() -> None:
    """Verify foreign key enforcement and unique (cart_id, dish_id) constraint."""
    async_engine, session_factory = await _create_test_session_factory()

    try:
        async with session_factory() as session:
            bad_dish = Dish(
                id="D9999",
                restaurant_id="R999",
                name="Orphan Dish",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=[],
                price=100,
                prep_minutes=10,
                rating=4.0,
            )
            session.add(bad_dish)
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()

            user = User(email="unique.test@example.com", password_hash="hashed")
            restaurant = Restaurant(
                id="R002",
                name="Idli House",
                city="Chennai",
                cuisine="South Indian",
                description="Soft idlis.",
                lat=13.0827,
                lng=80.2707,
                rating=4.4,
                open_hours="07:00-22:00",
                is_open=True,
                price_band=1,
            )
            dish = Dish(
                id="D0026",
                restaurant=restaurant,
                name="Idli Sambar",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=[],
                price=80,
                prep_minutes=10,
                rating=4.5,
            )
            cart = Cart(user=user, restaurant=restaurant, status="ACTIVE")
            session.add_all([user, restaurant, dish, cart])
            await session.flush()

            session.add(CartItem(cart=cart, dish=dish, quantity=1, unit_price_snapshot=80))
            await session.commit()

            session.add(CartItem(cart=cart, dish=dish, quantity=2, unit_price_snapshot=80))
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()
    finally:
        await async_engine.dispose()
