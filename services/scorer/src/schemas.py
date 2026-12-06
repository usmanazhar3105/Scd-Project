from typing import Any

from pydantic import BaseModel, Field


class ScoreRequest(BaseModel):
    rubric_version: str | None = None
    dimension: str
    idea_text: str
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)


class ModelScoreOutput(BaseModel):
    score: float = Field(ge=0.0, le=5.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str


class ScoreResponse(BaseModel):
    score: float | None = None
    confidence: float = 0.0
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str | None = None
    model: str | None = None
    rubric_version: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    used_fallback: bool = False
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    models: list[str]
    rubrics_available: list[str]
