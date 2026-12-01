import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-ideation"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8004

    # Claude Model
    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY", None)
    CLAUDE_MODEL: str = "claude-sonnet-4-6"

    # Upstream Services
    KB_SERVICE_URL: str = os.getenv("KB_SERVICE_URL", "http://localhost:8001")
    ANALYST_SERVICE_URL: str = os.getenv("ANALYST_SERVICE_URL", "http://localhost:8003")
    AGENTOPS_URL: str = os.getenv("AGENTOPS_URL", "http://localhost:8002")

    # Database fallback for direct KB card access
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/idea_validator",
    )

    # Ideation debate parameters
    IDEATOR_IDEAS_COUNT: int = 5
    MAX_DEBATE_ROUNDS: int = 3
    MIN_GAP_EVIDENCE_COUNT: int = 2
    SKEPTIC_REMOVAL_THRESHOLD: int = 2  # 2+ evidence-backed objections marks for removal


settings = Settings()
