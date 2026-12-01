import os
from pathlib import Path

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-verdict"
    PORT: int = 8008

    WEIGHTS_PATH: str = os.getenv(
        "WEIGHTS_PATH",
        str(Path(__file__).resolve().parent.parent.parent.parent / "config" / "weights.json"),
    )


settings = Settings()
