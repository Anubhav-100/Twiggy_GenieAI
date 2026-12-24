from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.routes.health import router as health_router
from backend.app.core.config import get_settings
from backend.app.db.database import dispose_db_engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and clean async resource shutdown."""
    yield
    await dispose_db_engine()


def create_app() -> FastAPI:
    """Create and configure the Twiggy Commerce FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title="Twiggy Commerce API",
        version="0.1.0",
        description="Food-commerce backend API for Twiggy Genie.",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )
    application.include_router(health_router)
    return application


app = create_app()
