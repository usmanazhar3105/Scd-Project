import os

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_KEY = "dev-insecure-jwt-secret-key-change-in-production-123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-gateway"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/idea_validator",
    )
    # Empty means: derive it from DATABASE_URL (used by Alembic).
    SYNC_DATABASE_URL: str = ""

    # JWT Authentication
    SECRET_KEY: str = DEV_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Rate Limiting
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_DEFAULT: str = "60/minute"
    # Discover and Validate cost model calls.
    RATE_LIMIT_RUNS: str = "10/minute"

    # Other services
    ORCHESTRATOR_URL: str = "http://localhost:8009"
    AGENTOPS_URL: str = "http://localhost:8002"
    REDIS_URL: str = ""
    VERDICT_CACHE_TTL_SECONDS: int = 60 * 60 * 24

    # Browser origins that can call the API, separated by commas.
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    @model_validator(mode="after")
    def check_secret_key(self) -> "Settings":
        # An empty value in .env means "not set".
        self.SECRET_KEY = self.SECRET_KEY or DEV_SECRET_KEY
        if self.APP_ENV == "production" and self.SECRET_KEY == DEV_SECRET_KEY:
            raise ValueError("Set SECRET_KEY before you run in production.")
        return self


settings = Settings()
