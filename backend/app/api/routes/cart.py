from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.db.session import get_db
from backend.app.models.cart import Cart, CartItem
from backend.app.models.dish import Dish
from backend.app.models.user import User
from backend.app.schemas.commerce import (
    AddCartItemRequest,
    CartItemResponse,
    CartResponse,
    UpdateCartItemRequest,
)
from backend.app.services.guardrails import check_dish_eligibility

router = APIRouter(prefix="/api/cart", tags=["cart"])


async def get_or_create_active_cart(db: AsyncSession, user_id: uuid.UUID) -> Cart:
    """Fetch the user's active cart with items/dishes/restaurant, or create a new one."""
    stmt = (
        select(Cart)
        .options(
            selectinload(Cart.restaurant),
            selectinload(Cart.items).selectinload(CartItem.dish),
        )
        .where(Cart.user_id == user_id, Cart.status == "ACTIVE")
        .order_by(Cart.created_at.desc())
        .execution_options(populate_existing=True)
    )
    cart = (await db.execute(stmt)).scalars().first()
    if cart is not None:
        return cart

    cart = Cart(user_id=user_id, status="ACTIVE")
    db.add(cart)
    await db.commit()
    return (await db.execute(stmt)).scalars().first()  # type: ignore[return-value]


def build_cart_response(cart: Cart) -> CartResponse:
    """Serialize a Cart ORM object using current dish prices."""
    items: list[CartItemResponse] = []
    subtotal = 0
    for item in sorted(cart.items, key=lambda entry: entry.created_at):
        unit_price = item.dish.price if item.dish else item.unit_price_snapshot
        line_total = unit_price * item.quantity
        subtotal += line_total
        items.append(
            CartItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish.name if item.dish else item.dish_id,
                veg_type=item.dish.veg_type if item.dish else "veg",
                quantity=item.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )
    return CartResponse(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name if cart.restaurant else None,
        status=cart.status,
        items=items,
        subtotal=subtotal,
    )


@router.get("", response_model=CartResponse)
async def view_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    """Return the authenticated user's active cart."""
    cart = await get_or_create_active_cart(db, current_user.id)
    return build_cart_response(cart)


@router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    payload: AddCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    """Add an eligible dish to the authenticated user's single-restaurant cart."""
    dish = (
        await db.execute(
            select(Dish).options(selectinload(Dish.restaurant)).where(Dish.id == payload.dish_id)
        )
    ).scalar_one_or_none()
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish {payload.dish_id!r} not found.",
        )

    eligible, reason = check_dish_eligibility(current_user.profile, dish, dish.restaurant)
    if not eligible:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=reason or "Dish is not eligible for your profile.",
        )

    cart = await get_or_create_active_cart(db, current_user.id)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart already contains items from another restaurant. Clear cart first.",
        )

    cart.restaurant_id = dish.restaurant_id
    existing_item = next((item for item in cart.items if item.dish_id == dish.id), None)
    if existing_item is not None:
        existing_item.quantity += payload.quantity
        existing_item.unit_price_snapshot = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=payload.quantity,
                unit_price_snapshot=dish.price,
            )
        )

    await db.commit()
    refreshed = await get_or_create_active_cart(db, current_user.id)
    return build_cart_response(refreshed)


@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_cart_item(
    item_id: uuid.UUID,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    """Update the quantity of a cart item owned by the authenticated user."""
    item = (
        await db.execute(
            select(CartItem)
            .join(Cart)
            .where(
                CartItem.id == item_id,
                Cart.user_id == current_user.id,
                Cart.status == "ACTIVE",
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    item.quantity = payload.quantity
    await db.commit()
    refreshed = await get_or_create_active_cart(db, current_user.id)
    return build_cart_response(refreshed)


@router.delete("/items/{item_id}", response_model=CartResponse)
async def remove_cart_item(
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    """Remove an item from the authenticated user's active cart."""
    item = (
        await db.execute(
            select(CartItem)
            .join(Cart)
            .where(
                CartItem.id == item_id,
                Cart.user_id == current_user.id,
                Cart.status == "ACTIVE",
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    cart_id = item.cart_id
    await db.delete(item)
    await db.flush()

    remaining = (
        await db.execute(select(CartItem.id).where(CartItem.cart_id == cart_id))
    ).first()
    if remaining is None:
        cart = (await db.execute(select(Cart).where(Cart.id == cart_id))).scalar_one()
        cart.restaurant_id = None

    await db.commit()
    refreshed = await get_or_create_active_cart(db, current_user.id)
    return build_cart_response(refreshed)


@router.delete("", response_model=CartResponse)
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    """Remove all items from the authenticated user's active cart."""
    cart = await get_or_create_active_cart(db, current_user.id)
    for item in list(cart.items):
        await db.delete(item)
    cart.restaurant_id = None
    await db.commit()
    refreshed = await get_or_create_active_cart(db, current_user.id)
    return build_cart_response(refreshed)
