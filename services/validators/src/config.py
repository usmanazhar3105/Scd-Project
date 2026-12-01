import os
from pathlib import Path

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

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

    SCORING_MODEL: str = "scoring-model-v1"


settings = Settings()
