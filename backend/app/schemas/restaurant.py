from __future__ import annotations

from pydantic import BaseModel


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_eta_minutes: int | None = None
    distance_km: float | None = None


class RestaurantListResponse(BaseModel):
    restaurants: list[RestaurantResponse]
    total: int


class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float


class MenuResponse(BaseModel):
    restaurant: RestaurantResponse
    dishes: list[DishResponse]
    total: int
