import uuid
from typing import Any

from pydantic import BaseModel, Field


class IdeaInput(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    niche: str | None = None
    gap_evidence_ids: list[str] = Field(default_factory=list)


class ProfileInput(BaseModel):
    skills: list[str] = Field(default_factory=list)
    hours_per_week: int = Field(default=20, ge=0, le=168)
    weeks_available: int = Field(default=12, ge=1, le=52)
    team_size: int = Field(default=1, ge=1)
    compute: str = Field(default="laptop")  # laptop, free_gpu, paid
    goal: str = Field(default="startup")  # startup, portfolio, course_project
    interests: list[str] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    evidence_id: str
    card_id: str | None = None
    title: str | None = None
    quote: str = ""
    source: str = "unknown"
    url: str | None = None


class DimensionScore(BaseModel):
    dimension: str
    score: float | None = None  # 0 to 5, null if the scorer abstains
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    reason: str
    rubric_version: str
    model: str | None = None


class ScoreIdeaRequest(BaseModel):
    idea: IdeaInput
    profile: ProfileInput
    run_id: str | None = None


class ScoreIdeaResponse(BaseModel):
    run_id: str
    scores: list[DimensionScore]
    evidence: list[EvidenceItem]
    cost_usd: float = 0.0
    fallbacks: int = 0


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    kb_service: str
    scorer_service: str
    agentops_service: str
    rubrics_available: list[str]
    rubric_versions: dict[str, str]
