import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-scorer"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8005

    # Backend Model
    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY", None)
    CLAUDE_MODEL: str = "claude-sonnet-4-6"
    # List prices of the hosted model in USD per million tokens. Check them.
    HOSTED_USD_PER_MTOK_IN: float = 3.0
    HOSTED_USD_PER_MTOK_OUT: float = 15.0

    # The fine-tuned model. Empty means not served.
    SCORER_MODEL_URL: str = ""
    # When set, each valid score is appended here as a draft training example.
    SCORER_CAPTURE_PATH: str = ""
    SCORER_MODEL_NAME: str = "scorer-lora@v1"
    MODEL_TIMEOUT_SECONDS: float = 20.0

    # Rubrics
    RUBRICS_DIR: str = os.getenv(
        "RUBRICS_DIR",
        str(Path(__file__).resolve().parent.parent.parent.parent / "rubrics"),
    )


settings = Settings()
