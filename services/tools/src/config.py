import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-tools"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8003

    # Redis Configuration
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str | None = os.getenv("REDIS_PASSWORD", None)
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Official API credentials. Empty means: call without them.
    GITHUB_TOKEN: str = ""
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = ""

    # Fetcher & Cache Configuration
    USER_AGENT: str = "idea-validator-bot/1.0"
    CACHE_TTL_SECONDS: int = 300  # 5 minutes
    ROBOTS_CACHE_TTL_SECONDS: int = 3600  # 1 hour
    RATE_LIMIT_DELAY_SECONDS: float = 1.0  # Max 1 req/sec per domain
    BACKOFF_DURATION_SECONDS: float = 10.0  # Backoff duration on 429
    REQUEST_TIMEOUT_SECONDS: float = 10.0
    MAX_REDIRECTS: int = 3


settings = Settings()
