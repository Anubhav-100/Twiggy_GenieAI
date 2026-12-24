from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"

    # Database
    database_url: str = ""

    # Authentication
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Commerce policies
    confirmation_expiry_minutes: int = 5
    high_value_threshold_inr: int = 2000
    delivery_fee_inr: int = 0
    tax_rate: float = 0.0

    # Service URLs
    commerce_api_base_url: str = ""
    mcp_server_url: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
