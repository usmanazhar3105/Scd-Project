import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-scouts"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8004

    # Tools Service (M5 /fetch)
    TOOLS_SERVICE_URL: str = os.getenv("TOOLS_SERVICE_URL", "http://localhost:8003")

    # Redis Configuration
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str | None = os.getenv("REDIS_PASSWORD", None)
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_QUEUE_KEY: str = "raw_items"

    # API Keys / Tokens
    GITHUB_TOKEN: str | None = os.getenv("GITHUB_TOKEN", None)
    REDDIT_CLIENT_ID: str | None = os.getenv("REDDIT_CLIENT_ID", None)
    REDDIT_CLIENT_SECRET: str | None = os.getenv("REDDIT_CLIENT_SECRET", None)

    # Scout Defaults
    DEFAULT_SCOUT_LIMIT: int = 10
    REQUEST_TIMEOUT: float = 15.0


settings = Settings()
