import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-critic"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8007

    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY", None)
    CLAUDE_MODEL: str = "claude-sonnet-4-6"

    KB_SERVICE_URL: str = os.getenv("KB_SERVICE_URL", "http://localhost:8001")
    AGENTOPS_URL: str = os.getenv("AGENTOPS_URL", "http://localhost:8002")
    BUDGET_THRESHOLD: float = float(os.getenv("BUDGET_THRESHOLD", "0.10"))


settings = Settings()
