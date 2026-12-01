from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ClarifyingAnswerRequest(BaseModel):
    answer: str = Field(
        min_length=1, description="Clarifying answer provided by the user"
    )
    question: str | None = Field(
        default=None, description="Optional question being answered"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Additional context or metadata"
    )


class ClarifyingAnswerResponse(BaseModel):
    status: str = "recorded"
    run_id: str
    answer: str
    question: str | None = None
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = ConfigDict(from_attributes=True)
