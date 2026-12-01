import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ProfileInput(BaseModel):
    skills: list[str] = Field(default_factory=list)
    hours_per_week: int = Field(ge=1, le=168, default=20)
    weeks_available: int = Field(ge=1, le=52, default=12)
    team_size: int = Field(ge=1, default=1)
    compute: str = Field(default="laptop")  # laptop, free_gpu, paid
    goal: str = Field(default="startup")  # startup, portfolio, course_project
    interests: list[str] = Field(default_factory=list)


class GapInput(BaseModel):
    niche: str
    gap_description: str
    supporting_card_ids: list[str] = Field(default_factory=list)


class ObjectionItem(BaseModel):
    objection: str
    evidence_ids: list[str] = Field(default_factory=list)


class IdeaItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    niche: str
    gap_evidence_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)  # Enriched by Gap Analyst
    objections: list[ObjectionItem] = Field(default_factory=list)  # Added by Skeptic
    survived: bool = True
    elimination_reason: str | None = None
    round_introduced: int = 1


class TraceRecord(BaseModel):
    run_id: str
    agent_name: str
    input_summary: str
    output_summary: str
    latency: float
    cost: float
    status: str
    timestamp: datetime


class GenerateRequest(BaseModel):
    gaps: list[GapInput] | None = None
    profile: ProfileInput
    max_rounds: int = Field(default=3, ge=1, le=5)


class GenerateResponse(BaseModel):
    status: str
    run_id: str
    rounds_completed: int
    ideas: list[IdeaItem]
    total_surviving: int
    traces: list[TraceRecord]


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    kb_service: str
    agentops_service: str
    claude_model: str
