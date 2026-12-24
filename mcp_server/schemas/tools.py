from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SearchRestaurantsOutput(BaseModel):
    restaurants: list[dict[str, Any]]
    total: int


class GetMenuOutput(BaseModel):
    restaurant: dict[str, Any]
    dishes: list[dict[str, Any]]
    total: int


class CartOutput(BaseModel):
    id: str
    restaurant_id: str | None
    restaurant_name: str | None
    status: str
    items: list[dict[str, Any]]
    subtotal: int


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    expires_at: str
    cart_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[dict[str, Any]]
    subtotal: int
    delivery_fee: int
    tax: int
    total: int
    eta_minutes: int
    requires_reconfirmation: bool
    high_value_threshold_inr: int
    warnings: list[str]


class PlaceOrderOutput(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str | None = None
    status: str
    subtotal: int
    delivery_fee: int
    tax: int
    total: int
    delivery_address: str | None
    eta_minutes: int
    created_at: str
    updated_at: str
    items: list[dict[str, Any]]


class TrackOrderOutput(PlaceOrderOutput):
    pass


class CancelOrderOutput(PlaceOrderOutput):
    pass
