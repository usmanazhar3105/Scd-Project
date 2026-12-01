import os
from pathlib import Path

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-scorer"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8005

    # Backend Model
    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY", None)
    CLAUDE_MODEL: str = "claude-sonnet-4-6"

    # Rubrics
    RUBRICS_DIR: str = os.getenv(
        "RUBRICS_DIR",
        str(Path(__file__).resolve().parent.parent.parent.parent / "rubrics"),
    )


settings = Settings()
