from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.api.routes.cart import build_cart_response, get_or_create_active_cart
from backend.app.core.config import get_settings
from backend.app.db.session import get_db
from backend.app.models.cart import Cart
from backend.app.models.order import Order, OrderConfirmation, OrderItem
from backend.app.models.user import User
from backend.app.schemas.commerce import (
    OrderItemResponse,
    OrderListResponse,
    OrderPreviewResponse,
    OrderResponse,
    PlaceOrderRequest,
)
from backend.app.services.eta import calculate_delivery_eta
from backend.app.services.guardrails import check_dish_eligibility
from backend.app.services.order_lifecycle import (
    CANCELLABLE_STATUSES,
    compute_cart_fingerprint,
    next_lifecycle_status,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _to_order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else None,
        status=order.status,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        tax=order.tax,
        total=order.total,
        delivery_address=order.delivery_address,
        eta_minutes=order.eta_minutes,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[
            OrderItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish_name_snapshot,
                unit_price=item.unit_price_snapshot,
                quantity=item.quantity,
                line_total=item.unit_price_snapshot * item.quantity,
            )
            for item in order.items
        ],
    )


def _validate_cart_for_checkout(
    cart: Cart,
    user: User,
) -> tuple[int, int, int, int, int, str]:
    """Revalidate cart contents, restaurant open state, diet/allergens, and compute totals & ETA."""
    if not cart.items or not cart.restaurant_id or cart.restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty.",
        )

    for item in cart.items:
        eligible, reason = check_dish_eligibility(user.profile, item.dish, cart.restaurant)
        if not eligible:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=reason or "Cart contains an ineligible item.",
            )

    settings = get_settings()
    subtotal = sum(item.dish.price * item.quantity for item in cart.items)
    delivery_fee = settings.delivery_fee_inr
    tax = round(subtotal * settings.tax_rate)
    total = subtotal + delivery_fee + tax

    max_prep = max(item.dish.prep_minutes for item in cart.items)
    profile = user.profile
    eta_minutes, _ = calculate_delivery_eta(
        prep_minutes=max_prep,
        restaurant_lat=cart.restaurant.lat,
        restaurant_lng=cart.restaurant.lng,
        user_lat=profile.lat if profile else None,
        user_lng=profile.lng if profile else None,
        user_city=profile.city if profile else cart.restaurant.city,
    )

    fingerprint = compute_cart_fingerprint(
        cart.id,
        cart.restaurant_id,
        [(item.dish_id, item.quantity, item.dish.price) for item in cart.items],
    )
    return subtotal, delivery_fee, tax, total, eta_minutes, fingerprint


@router.post("/preview", response_model=OrderPreviewResponse)
async def preview_order(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderPreviewResponse:
    """Revalidate the active cart and generate a single-use, expiring confirmation ID."""
    cart = await get_or_create_active_cart(db, current_user.id)
    subtotal, delivery_fee, tax, total, eta_minutes, fingerprint = _validate_cart_for_checkout(
        cart, current_user
    )

    settings = get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.confirmation_expiry_minutes)
    confirmation_id = f"conf_{secrets.token_urlsafe(24)}"

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=current_user.id,
        cart_id=cart.id,
        cart_fingerprint=fingerprint,
        total_snapshot=total,
        expires_at=expires_at,
    )
    db.add(confirmation)
    await db.commit()

    requires_reconfirmation = total > settings.high_value_threshold_inr
    warnings: list[str] = []
    if requires_reconfirmation:
        warnings.append(
            f"Order total (₹{total}) exceeds ₹{settings.high_value_threshold_inr}. "
            "Explicit high-value re-confirmation is required before placing the order."
        )
    if (
        current_user.profile is not None
        and current_user.profile.default_budget is not None
        and total > current_user.profile.default_budget
    ):
        warnings.append(
            f"Order total (₹{total}) exceeds your default budget "
            f"(₹{current_user.profile.default_budget})."
        )

    cart_response = build_cart_response(cart)
    return OrderPreviewResponse(
        confirmation_id=confirmation_id,
        expires_at=expires_at,
        cart_id=cart.id,
        restaurant_id=cart.restaurant_id,  # type: ignore[arg-type]
        restaurant_name=cart.restaurant.name,  # type: ignore[union-attr]
        items=cart_response.items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax=tax,
        total=total,
        eta_minutes=eta_minutes,
        requires_reconfirmation=requires_reconfirmation,
        high_value_threshold_inr=settings.high_value_threshold_inr,
        warnings=warnings,
    )


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def place_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Atomically validate and consume a confirmation ID and place an order."""
    confirmation = (
        await db.execute(
            select(OrderConfirmation).where(
                OrderConfirmation.id == payload.confirmation_id,
                OrderConfirmation.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if confirmation is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid confirmation ID.",
        )
    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation ID has already been used.",
        )

    now = datetime.now(timezone.utc)
    if _ensure_utc(confirmation.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation ID has expired. Please preview the order again.",
        )

    cart = await get_or_create_active_cart(db, current_user.id)
    if cart.id != confirmation.cart_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation ID does not match the active cart.",
        )

    subtotal, delivery_fee, tax, total, eta_minutes, fingerprint = _validate_cart_for_checkout(
        cart, current_user
    )
    if fingerprint != confirmation.cart_fingerprint:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart has changed since preview. Please generate a new order preview.",
        )

    settings = get_settings()
    if total > settings.high_value_threshold_inr and not payload.confirm_high_value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order total (₹{total}) exceeds ₹{settings.high_value_threshold_inr}. "
                "Set confirm_high_value=true after explicit user re-confirmation."
            ),
        )

    confirmation.used_at = now
    cart.status = "CONVERTED"

    profile = current_user.profile
    order = Order(
        user_id=current_user.id,
        restaurant_id=cart.restaurant_id,  # type: ignore[arg-type]
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax=tax,
        total=total,
        delivery_address=profile.address if profile else None,
        delivery_lat=profile.lat if profile else None,
        delivery_lng=profile.lng if profile else None,
        eta_minutes=eta_minutes,
    )
    db.add(order)
    await db.flush()

    for item in cart.items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish_id,
                dish_name_snapshot=item.dish.name,
                unit_price_snapshot=item.dish.price,
                quantity=item.quantity,
            )
        )

    await db.commit()
    loaded = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.restaurant), selectinload(Order.items))
            .where(Order.id == order.id)
        )
    ).scalar_one()
    return _to_order_response(loaded)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderListResponse:
    """List order history for the authenticated user."""
    orders = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.restaurant), selectinload(Order.items))
            .where(Order.user_id == current_user.id)
            .order_by(Order.created_at.desc())
        )
    ).scalars().all()
    responses = [_to_order_response(o) for o in orders]
    return OrderListResponse(orders=responses, total=len(responses))


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Retrieve and track an order owned by the authenticated user."""
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.restaurant), selectinload(Order.items))
            .where(Order.id == order_id, Order.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )
    return _to_order_response(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Cancel an order owned by the authenticated user if in PLACED or ACCEPTED state."""
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.restaurant), selectinload(Order.items))
            .where(Order.id == order_id, Order.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )
    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order in status {order.status!r} cannot be cancelled.",
        )

    order.status = "CANCELLED"
    await db.commit()
    await db.refresh(order)
    return _to_order_response(order)


@router.post("/{order_id}/advance", response_model=OrderResponse)
async def advance_order_lifecycle(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Advance an order to the next delivery lifecycle status."""
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.restaurant), selectinload(Order.items))
            .where(Order.id == order_id, Order.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    next_status = next_lifecycle_status(order.status)
    if next_status is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order in terminal status {order.status!r} cannot be advanced.",
        )

    order.status = next_status
    await db.commit()
    await db.refresh(order)
    return _to_order_response(order)
