import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "idea-validator-kb"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8001

    # Database & Redis
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/idea_validator",
    )
    SYNC_DATABASE_URL: str = os.getenv(
        "SYNC_DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/idea_validator",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Embedding & Reranker models
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY", None)
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536
    CROSS_ENCODER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Search & Scoring Parameters
    WEIGHT_VECTOR: float = 0.6
    WEIGHT_KEYWORD: float = 0.4
    RERANK_CANDIDATES_LIMIT: int = 20
    CACHE_TTL_SECONDS: int = 3600  # 1 hour


settings = Settings()
