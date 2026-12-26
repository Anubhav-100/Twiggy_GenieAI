from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.cart import router as cart_router
from backend.app.api.routes.dishes import router as dishes_router
from backend.app.api.routes.eval import router as eval_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.orders import router as orders_router
from backend.app.api.routes.profile import router as profile_router
from backend.app.api.routes.restaurants import router as restaurants_router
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
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(profile_router)
    application.include_router(eval_router)
    application.include_router(restaurants_router)
    application.include_router(dishes_router)
    application.include_router(cart_router)
    application.include_router(orders_router)
    return application


app = create_app()
