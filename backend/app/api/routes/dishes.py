from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.routes.restaurants import _to_dish_response
from backend.app.db.session import get_db
from backend.app.models.dish import Dish
from backend.app.schemas.restaurant import DishResponse

router = APIRouter(prefix="/api/dishes", tags=["dishes"])


@router.get("/{dish_id}", response_model=DishResponse)
async def get_dish(
    dish_id: str,
    db: AsyncSession = Depends(get_db),
) -> DishResponse:
    """Retrieve details for a single dish by dataset ID."""
    dish = (await db.execute(select(Dish).where(Dish.id == dish_id))).scalar_one_or_none()
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish {dish_id!r} not found.",
        )
    return _to_dish_response(dish)
