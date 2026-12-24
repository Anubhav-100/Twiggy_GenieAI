from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.session import get_db
from backend.app.models.user import User, UserProfile
from backend.app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    SignupRequest,
    UserProfileResponse,
    UserResponse,
)
from backend.app.services.eta import get_city_fallback_coordinates
from backend.app.services.guardrails import normalize_allergens

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_response(user: User) -> UserResponse:
    profile = user.profile
    return UserResponse(
        id=user.id,
        email=user.email,
        profile=(
            UserProfileResponse(
                user_id=profile.user_id,
                city=profile.city,
                address=profile.address,
                lat=profile.lat,
                lng=profile.lng,
                diet=profile.diet,  # type: ignore[arg-type]
                allergens=list(profile.allergens),
                default_budget=profile.default_budget,
            )
            if profile is not None
            else None
        ),
    )


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Register a new user account with email, password, and initial profile."""
    normalized_email = payload.email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    coords = get_city_fallback_coordinates(payload.city) if payload.city else None
    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
    )
    user.profile = UserProfile(
        city=payload.city,
        lat=coords[0] if coords else None,
        lng=coords[1] if coords else None,
        diet=payload.diet,
        allergens=normalize_allergens(payload.allergens),
        default_budget=payload.default_budget,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user, attribute_names=["profile"])

    token = create_access_token(user.id, user.email)
    return AuthResponse(token=token, user=_to_user_response(user))


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.strip().lower()
    user = (
        await db.execute(
            select(User).options(selectinload(User.profile)).where(User.email == normalized_email)
        )
    ).scalar_one_or_none()
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id, user.email)
    return AuthResponse(token=token, user=_to_user_response(user))
