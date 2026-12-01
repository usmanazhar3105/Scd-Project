import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-analyst"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8002

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/idea_validator",
    )
    SYNC_DATABASE_URL: str = os.getenv(
        "SYNC_DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/idea_validator",
    )
    KB_SERVICE_URL: str = os.getenv("KB_SERVICE_URL", "http://localhost:8001")

    # Clustering & Analytics Parameters
    KMEANS_CLUSTERS: int = 20
    SLOPE_RISING_THRESHOLD: float = 0.5
    SLOPE_SATURATED_THRESHOLD: float = -0.2
    GAP_MAX_SLOPE: float = 0.1
    GAP_MIN_COMPLAINTS: int = 1

    # Scheduler configuration
    ENABLE_WEEKLY_SCHEDULER: bool = True
    SCHEDULE_DAY_OF_WEEK: str = "mon"
    SCHEDULE_HOUR: int = 3


settings = Settings()
