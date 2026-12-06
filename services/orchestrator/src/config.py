import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "idea-validator-orchestrator"
    PORT: int = int(os.getenv("PORT", "8009"))

    # Service URLs
    ANALYST_URL: str = "http://localhost:8003"
    IDEATION_URL: str = "http://localhost:8004"
    VALIDATORS_URL: str = "http://localhost:8006"
    VERDICT_URL: str = "http://localhost:8008"
    CRITIC_URL: str = "http://localhost:8007"
    AGENTOPS_URL: str = "http://localhost:8002"
    KB_URL: str = "http://localhost:8001"
    SCOUTS_URL: str = "http://localhost:8011"
    # Run state survives a restart when Redis is set.
    REDIS_URL: str = ""

    # Guardrails
    STEP_TIMEOUT_SECONDS: float = 30.0
    SCORING_TIMEOUT_SECONDS: float = 90.0
    DISCOVER_TIMEOUT_SECONDS: float = 180.0
    MAX_RETRIES: int = 2
    RETRY_BASE_SECONDS: float = 0.5
    BUDGET_CAP_USD: float = 0.50
    APPROVAL_THRESHOLD_USD: float = 0.10

    # Cost estimates, shown to the user before the work starts.
    COST_PER_MODEL_CALL_USD: float = 0.015
    COST_PER_PAGE_USD: float = 0.002
    DEEP_SEARCH_ITEMS_PER_SOURCE: int = 10

    # Questions are asked only for a description shorter than this.
    SHORT_DESCRIPTION_WORDS: int = 30
    MAX_DISCOVER_IDEAS: int = 5


settings = Settings()
