from typing import Any

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    evidence_id: str | None = None
    card_id: str | None = None
    quote: str
    source: str | None = None
    url: str | None = None


class ScoreRequest(BaseModel):
    rubric_version: str | None = "1.0.0"
    dimension: str
    idea_text: str
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)


class ClaudeScoreOutput(BaseModel):
    score: float = Field(ge=0.0, le=5.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str


class ScoreResponse(BaseModel):
    score: float | None = None
    confidence: float = 0.0
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str | None = None
    model: str = "claude-sonnet-4-6"
    rubric_version: str = "1.0.0"
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    model: str
    rubrics_available: list[str]
