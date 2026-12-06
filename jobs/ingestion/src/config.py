import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-ingestion-job"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/idea_validator",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_QUEUE_KEY: str = "raw_items"
    TOOLS_SERVICE_URL: str = "http://localhost:8003"
    AGENTOPS_URL: str = "http://localhost:8002"

    # OpenAI Embeddings
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY", None)
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536

    # Ingestion Parameters
    MAX_TEXT_LENGTH: int = 2000
    CHUNK_TOKEN_SIZE: int = 300
    CHUNK_TOKEN_OVERLAP: int = 25
    BATCH_SIZE: int = 100


settings = Settings()
