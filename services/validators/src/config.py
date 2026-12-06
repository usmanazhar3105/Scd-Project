import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-validators"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8006

    # Upstream Services
    KB_SERVICE_URL: str = os.getenv("KB_SERVICE_URL", "http://localhost:8001")
    SCORER_SERVICE_URL: str = os.getenv("SCORER_SERVICE_URL", "http://localhost:8005")  # M10
    AGENTOPS_URL: str = os.getenv("AGENTOPS_URL", "http://localhost:8002")  # M13

    # Rubrics Directory
    RUBRICS_DIR: str = os.getenv(
        "RUBRICS_DIR",
        str(Path(__file__).resolve().parent.parent.parent.parent / "rubrics"),
    )

    KB_TIMEOUT_SECONDS: float = 15.0
    SCORER_TIMEOUT_SECONDS: float = 25.0


settings = Settings()
