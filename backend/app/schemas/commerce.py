from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, gt=0, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(gt=0, le=50)


class CartItemResponse(BaseModel):
    id: uuid.UUID
    dish_id: str
    dish_name: str
    veg_type: str
    quantity: int
    unit_price: int
    line_total: int


class CartResponse(BaseModel):
    id: uuid.UUID
    restaurant_id: str | None
    restaurant_name: str | None
    status: str
    items: list[CartItemResponse]
    subtotal: int


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart_id: uuid.UUID
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemResponse]
    subtotal: int
    delivery_fee: int
    tax: int
    total: int
    eta_minutes: int
    requires_reconfirmation: bool
    high_value_threshold_inr: int
    warnings: list[str]


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=128)
    confirm_high_value: bool = False


class OrderItemResponse(BaseModel):
    id: uuid.UUID
    dish_id: str
    dish_name: str
    unit_price: int
    quantity: int
    line_total: int


class OrderResponse(BaseModel):
    id: uuid.UUID
    restaurant_id: str
    restaurant_name: str | None = None
    status: str
    subtotal: int
    delivery_fee: int
    tax: int
    total: int
    delivery_address: str | None
    eta_minutes: int
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]


class OrderListResponse(BaseModel):
    orders: list[OrderResponse]
    total: int
