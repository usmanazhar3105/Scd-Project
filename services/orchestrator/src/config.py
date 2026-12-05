import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "idea-validator-orchestrator"
    PORT: int = int(os.getenv("PORT", "8009"))

    # Service URLs
    ANALYST_URL: str = os.getenv("ANALYST_URL", "http://localhost:8003")
    IDEATION_URL: str = os.getenv("IDEATION_URL", "http://localhost:8004")
    VALIDATORS_URL: str = os.getenv("VALIDATORS_URL", "http://localhost:8006")
    SCORER_URL: str = os.getenv("SCORER_URL", "http://localhost:8005")
    VERDICT_URL: str = os.getenv("VERDICT_URL", "http://localhost:8008")
    CRITIC_URL: str = os.getenv("CRITIC_URL", "http://localhost:8007")
    AGENTOPS_URL: str = os.getenv("AGENTOPS_URL", "http://localhost:8002")

    # Guardrails
    STEP_TIMEOUT_SECONDS: float = 30.0
    BUDGET_CAP_USD: float = 0.50
    APPROVAL_THRESHOLD_USD: float = 0.10
    MAX_RETRIES: int = 2


settings = Settings()
