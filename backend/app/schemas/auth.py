from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    city: str | None = Field(default=None, max_length=100)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int | None = Field(default=None, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    user_id: uuid.UUID
    city: str | None
    address: str | None
    lat: float | None
    lng: float | None
    diet: DietType
    allergens: list[str]
    default_budget: int | None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    profile: UserProfileResponse | None


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    user: UserResponse


class UpdateProfileRequest(BaseModel):
    city: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    diet: DietType | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, gt=0)


class EvalProfileInput(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: int | None = Field(default=None, gt=0)


class EvalTokenRequest(BaseModel):
    profile: EvalProfileInput


class EvalTokenResponse(BaseModel):
    token: str
