from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.api.routes.auth import _to_user_response
from backend.app.db.session import get_db
from backend.app.models.user import User, UserProfile
from backend.app.schemas.auth import UpdateProfileRequest, UserResponse
from backend.app.services.eta import get_city_fallback_coordinates
from backend.app.services.guardrails import normalize_allergens

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.get("", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user and their profile."""
    return _to_user_response(current_user)


@router.patch("/profile", response_model=UserResponse)
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update the authenticated user's profile preferences and delivery location."""
    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id, diet="veg", allergens=[])
        current_user.profile = profile
        db.add(profile)

    if payload.city is not None:
        profile.city = payload.city
        if payload.lat is None and payload.lng is None and profile.lat is None and profile.lng is None:
            coords = get_city_fallback_coordinates(payload.city)
            if coords is not None:
                profile.lat, profile.lng = coords
    if payload.address is not None:
        profile.address = payload.address
    if payload.lat is not None:
        profile.lat = payload.lat
    if payload.lng is not None:
        profile.lng = payload.lng
    if payload.diet is not None:
        profile.diet = payload.diet
    if payload.allergens is not None:
        profile.allergens = normalize_allergens(payload.allergens)
    if payload.default_budget is not None:
        profile.default_budget = payload.default_budget

    await db.commit()
    await db.refresh(current_user, attribute_names=["profile"])
    return _to_user_response(current_user)
