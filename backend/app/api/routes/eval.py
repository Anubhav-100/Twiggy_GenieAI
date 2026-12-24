from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import create_access_token
from backend.app.db.session import get_db
from backend.app.models.user import User, UserProfile
from backend.app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from backend.app.services.eta import get_city_fallback_coordinates
from backend.app.services.guardrails import normalize_allergens

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_200_OK)
async def create_eval_token(
    payload: EvalTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> EvalTokenResponse:
    """Create a fresh isolated user with the requested evaluation profile and return a bearer token."""
    user_id = uuid.uuid4()
    email = f"eval-{user_id.hex}@eval.twiggy.local"
    coords = get_city_fallback_coordinates(payload.profile.city)

    user = User(id=user_id, email=email, password_hash=None)
    user.profile = UserProfile(
        user_id=user_id,
        city=payload.profile.city,
        address=f"{payload.profile.city} Center",
        lat=coords[0] if coords else None,
        lng=coords[1] if coords else None,
        diet=payload.profile.diet,
        allergens=normalize_allergens(payload.profile.allergens),
        default_budget=payload.profile.budget,
    )
    db.add(user)
    await db.commit()

    token = create_access_token(user_id=user.id, email=user.email)
    return EvalTokenResponse(token=token)
