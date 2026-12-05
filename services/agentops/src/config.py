import os
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "idea-validator-agentops"
    PORT: int = int(os.getenv("PORT", "8002"))
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/idea_validator",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    TRACES_DIR: str = os.getenv(
        "TRACES_DIR",
        str(Path(__file__).resolve().parent.parent / "traces"),
    )
    BUDGET_CAP_USD: float = float(os.getenv("BUDGET_CAP_USD", "1.00"))
    TOKEN_CAP: int = int(os.getenv("TOKEN_CAP", "50000"))


settings = Settings()
