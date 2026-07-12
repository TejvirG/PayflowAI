"""
Application configuration.

Loads settings from environment variables using Pydantic's BaseSettings.
All configuration should be accessed through the `settings` singleton.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    APP_NAME: str = "PayFlow AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = (
        "postgresql+psycopg2://payflow:payflow@db:5432/payflow_db"
    )

    # JWT
    JWT_SECRET_KEY: str = "CHANGE_ME_SUPER_SECRET_KEY"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # API Keys
    API_KEY_PREFIX_LIVE: str = "pf_live_"

    # Fraud detection
    FRAUD_AMOUNT_THRESHOLD: float = 100000.0
    FRAUD_VELOCITY_WINDOW_SECONDS: int = 60
    FRAUD_VELOCITY_MAX_PAYMENTS: int = 5
    FRAUD_MAX_FAILED_PAYMENTS: int = 3
    FRAUD_REJECT_SCORE: int = 70

    # CORS
    CORS_ORIGINS: str = "*"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (loaded once per process)."""
    return Settings()


settings = get_settings()
