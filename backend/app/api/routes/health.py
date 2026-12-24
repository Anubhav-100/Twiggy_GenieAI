from fastapi import APIRouter
from pydantic import BaseModel

from backend.app.core.config import get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    env: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Basic liveness health check for the Commerce API."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="twiggy-commerce-api",
        env=settings.app_env,
    )
