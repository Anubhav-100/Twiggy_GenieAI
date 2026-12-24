from __future__ import annotations

import asyncio
import csv
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.database import dispose_db_engine
from backend.app.db.session import AsyncSessionLocal
from backend.app.models.dish import Dish
from backend.app.models.restaurant import Restaurant

DEFAULT_DATASET_DIR = Path(__file__).resolve().parents[3] / "twiggy_dataset"


class RestaurantSeedRow(BaseModel):
    """Validated restaurant record from twiggy_dataset."""

    id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    city: str = Field(min_length=1)
    cuisine: str = Field(min_length=1)
    description: str
    lat: float
    lng: float
    rating: float = Field(ge=0.0, le=5.0)
    open_hours: str = Field(min_length=1)
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishSeedRow(BaseModel):
    """Validated dish record from twiggy_dataset."""

    id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float = Field(ge=0.0, le=5.0)


@dataclass(frozen=True)
class SeedResult:
    """Summary of an idempotent dataset seeding run."""

    restaurants_inserted: int
    dishes_inserted: int
    total_restaurants: int
    total_dishes: int


def _parse_bool(value: str | bool) -> bool:
    if isinstance(value, bool):
        return value
    normalized = value.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def _parse_allergens_csv(value: str) -> list[str]:
    cleaned = value.strip()
    if not cleaned:
        return []
    return [item.strip() for item in cleaned.split(";") if item.strip()]


def load_restaurants_json(dataset_dir: Path = DEFAULT_DATASET_DIR) -> list[RestaurantSeedRow]:
    """Load and validate restaurants from restaurants.json."""
    raw = json.loads((dataset_dir / "restaurants.json").read_text(encoding="utf-8"))
    return [RestaurantSeedRow.model_validate(item) for item in raw]


def load_restaurants_csv(dataset_dir: Path = DEFAULT_DATASET_DIR) -> list[RestaurantSeedRow]:
    """Load and validate restaurants from restaurants.csv."""
    with (dataset_dir / "restaurants.csv").open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            RestaurantSeedRow.model_validate(
                {
                    **row,
                    "lat": float(row["lat"]),
                    "lng": float(row["lng"]),
                    "rating": float(row["rating"]),
                    "is_open": _parse_bool(row["is_open"]),
                    "price_band": int(row["price_band"]),
                }
            )
            for row in reader
        ]


def load_dishes_json(dataset_dir: Path = DEFAULT_DATASET_DIR) -> list[DishSeedRow]:
    """Load and validate dishes from dishes.json."""
    raw = json.loads((dataset_dir / "dishes.json").read_text(encoding="utf-8"))
    return [DishSeedRow.model_validate(item) for item in raw]


def load_dishes_csv(dataset_dir: Path = DEFAULT_DATASET_DIR) -> list[DishSeedRow]:
    """Load and validate dishes from dishes.csv."""
    with (dataset_dir / "dishes.csv").open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            DishSeedRow.model_validate(
                {
                    **row,
                    "jain_friendly": _parse_bool(row["jain_friendly"]),
                    "spice_level": int(row["spice_level"]),
                    "allergens": _parse_allergens_csv(row["allergens"]),
                    "price": int(row["price"]),
                    "prep_minutes": int(row["prep_minutes"]),
                    "rating": float(row["rating"]),
                }
            )
            for row in reader
        ]


def validate_dataset(
    dataset_dir: Path = DEFAULT_DATASET_DIR,
) -> tuple[list[RestaurantSeedRow], list[DishSeedRow]]:
    """Validate JSON/CSV parity, unique IDs, and dish-to-restaurant foreign keys."""
    restaurants_json = load_restaurants_json(dataset_dir)
    restaurants_csv = load_restaurants_csv(dataset_dir)
    if restaurants_json != restaurants_csv:
        raise ValueError("restaurants.json and restaurants.csv do not match.")

    dishes_json = load_dishes_json(dataset_dir)
    dishes_csv = load_dishes_csv(dataset_dir)
    if dishes_json != dishes_csv:
        raise ValueError("dishes.json and dishes.csv do not match.")

    restaurant_ids = {r.id for r in restaurants_json}
    if len(restaurant_ids) != len(restaurants_json):
        raise ValueError("Duplicate restaurant IDs detected in dataset.")

    dish_ids = {d.id for d in dishes_json}
    if len(dish_ids) != len(dishes_json):
        raise ValueError("Duplicate dish IDs detected in dataset.")

    missing_refs = {d.restaurant_id for d in dishes_json if d.restaurant_id not in restaurant_ids}
    if missing_refs:
        raise ValueError(f"Dishes reference unknown restaurant IDs: {sorted(missing_refs)}")

    return restaurants_json, dishes_json


async def seed_restaurants(
    session: AsyncSession,
    restaurants: Sequence[RestaurantSeedRow],
) -> int:
    """Insert missing restaurants asynchronously and return the number of rows added."""
    existing_ids = set((await session.execute(select(Restaurant.id))).scalars().all())
    to_insert = [
        Restaurant(
            id=row.id,
            name=row.name,
            city=row.city,
            cuisine=row.cuisine,
            description=row.description,
            lat=row.lat,
            lng=row.lng,
            rating=row.rating,
            open_hours=row.open_hours,
            is_open=row.is_open,
            price_band=row.price_band,
        )
        for row in restaurants
        if row.id not in existing_ids
    ]
    if to_insert:
        session.add_all(to_insert)
        await session.flush()
    return len(to_insert)


async def seed_dishes(
    session: AsyncSession,
    dishes: Sequence[DishSeedRow],
) -> int:
    """Insert missing dishes asynchronously and return the number of rows added."""
    existing_ids = set((await session.execute(select(Dish.id))).scalars().all())
    to_insert = [
        Dish(
            id=row.id,
            restaurant_id=row.restaurant_id,
            name=row.name,
            veg_type=row.veg_type,
            jain_friendly=row.jain_friendly,
            spice_level=row.spice_level,
            allergens=list(row.allergens),
            price=row.price,
            prep_minutes=row.prep_minutes,
            rating=row.rating,
        )
        for row in dishes
        if row.id not in existing_ids
    ]
    if to_insert:
        session.add_all(to_insert)
        await session.flush()
    return len(to_insert)


async def seed_database(
    session: AsyncSession,
    dataset_dir: Path = DEFAULT_DATASET_DIR,
) -> SeedResult:
    """Validate and idempotently seed restaurants and dishes into the database."""
    restaurants, dishes = validate_dataset(dataset_dir)
    restaurants_inserted = await seed_restaurants(session, restaurants)
    dishes_inserted = await seed_dishes(session, dishes)
    await session.commit()

    total_restaurants = (await session.execute(select(func.count(Restaurant.id)))).scalar_one()
    total_dishes = (await session.execute(select(func.count(Dish.id)))).scalar_one()
    return SeedResult(
        restaurants_inserted=restaurants_inserted,
        dishes_inserted=dishes_inserted,
        total_restaurants=total_restaurants,
        total_dishes=total_dishes,
    )


async def main() -> None:
    """CLI entry point for idempotent asynchronous dataset seeding."""
    try:
        async with AsyncSessionLocal() as session:
            result = await seed_database(session)
        print(
            f"Seed complete: +{result.restaurants_inserted} restaurants "
            f"(total={result.total_restaurants}), +{result.dishes_inserted} dishes "
            f"(total={result.total_dishes})."
        )
    finally:
        await dispose_db_engine()


if __name__ == "__main__":
    asyncio.run(main())
