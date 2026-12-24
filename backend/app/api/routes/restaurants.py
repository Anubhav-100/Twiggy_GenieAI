from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db
from backend.app.models.dish import Dish
from backend.app.models.restaurant import Restaurant
from backend.app.schemas.restaurant import (
    DishResponse,
    MenuResponse,
    RestaurantListResponse,
    RestaurantResponse,
)
from backend.app.services.eta import calculate_delivery_eta
from backend.app.services.guardrails import has_allergen_conflict, is_diet_compatible

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])

_BASELINE_RESTAURANT_PREP_MINUTES = 20


def _to_restaurant_response(
    restaurant: Restaurant,
    user_lat: float | None = None,
    user_lng: float | None = None,
    user_city: str | None = None,
) -> RestaurantResponse:
    eta_minutes, distance_km = calculate_delivery_eta(
        prep_minutes=_BASELINE_RESTAURANT_PREP_MINUTES,
        restaurant_lat=restaurant.lat,
        restaurant_lng=restaurant.lng,
        user_lat=user_lat,
        user_lng=user_lng,
        user_city=user_city or restaurant.city,
    )
    return RestaurantResponse(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        description=restaurant.description,
        lat=restaurant.lat,
        lng=restaurant.lng,
        rating=restaurant.rating,
        open_hours=restaurant.open_hours,
        is_open=restaurant.is_open,
        price_band=restaurant.price_band,
        estimated_eta_minutes=eta_minutes,
        distance_km=distance_km,
    )


def _to_dish_response(dish: Dish) -> DishResponse:
    return DishResponse(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens),
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
    )


@router.get("", response_model=RestaurantListResponse)
async def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    is_open: bool | None = None,
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    q: str | None = None,
    max_eta: int | None = Query(default=None, gt=0),
    user_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    user_lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    db: AsyncSession = Depends(get_db),
) -> RestaurantListResponse:
    """List and filter restaurants by city, cuisine, rating, availability, price band, search query, and ETA."""
    stmt = select(Restaurant)

    if city:
        stmt = stmt.where(Restaurant.city.ilike(city.strip()))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open == is_open)
    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= max_price_band)
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(or_(Restaurant.name.ilike(term), Restaurant.cuisine.ilike(term)))

    stmt = stmt.order_by(Restaurant.rating.desc(), Restaurant.id.asc())
    rows = (await db.execute(stmt)).scalars().all()

    responses = [
        _to_restaurant_response(r, user_lat=user_lat, user_lng=user_lng, user_city=city)
        for r in rows
    ]
    if max_eta is not None:
        responses = [
            r
            for r in responses
            if r.estimated_eta_minutes is not None and r.estimated_eta_minutes <= max_eta
        ]

    return RestaurantListResponse(restaurants=responses, total=len(responses))


@router.get("/{restaurant_id}", response_model=RestaurantResponse)
async def get_restaurant(
    restaurant_id: str,
    user_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    user_lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    db: AsyncSession = Depends(get_db),
) -> RestaurantResponse:
    """Retrieve details for a single restaurant by ID."""
    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    ).scalar_one_or_none()
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant {restaurant_id!r} not found.",
        )
    return _to_restaurant_response(restaurant, user_lat=user_lat, user_lng=user_lng)


@router.get("/{restaurant_id}/menu", response_model=MenuResponse)
async def get_restaurant_menu(
    restaurant_id: str,
    veg_type: str | None = None,
    diet: str | None = None,
    jain_friendly: bool | None = None,
    max_spice_level: int | None = Query(default=None, ge=0, le=5),
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    exclude_allergens: list[str] | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> MenuResponse:
    """Retrieve and filter a restaurant's menu dishes while preserving original dataset IDs."""
    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    ).scalar_one_or_none()
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant {restaurant_id!r} not found.",
        )

    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)
    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type.strip().lower())
    if jain_friendly is not None:
        stmt = stmt.where(Dish.jain_friendly == jain_friendly)
    if max_spice_level is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice_level)
    if min_price is not None:
        stmt = stmt.where(Dish.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if min_rating is not None:
        stmt = stmt.where(Dish.rating >= min_rating)

    stmt = stmt.order_by(Dish.id.asc())
    dishes = (await db.execute(stmt)).scalars().all()

    filtered: list[DishResponse] = []
    for dish in dishes:
        if diet and not is_diet_compatible(diet, dish.veg_type, dish.jain_friendly):
            continue
        if exclude_allergens and has_allergen_conflict(exclude_allergens, dish.allergens):
            continue
        filtered.append(_to_dish_response(dish))

    return MenuResponse(
        restaurant=_to_restaurant_response(restaurant),
        dishes=filtered,
        total=len(filtered),
    )
