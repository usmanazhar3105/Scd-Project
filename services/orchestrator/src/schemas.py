from typing import Any, Optional
from pydantic import BaseModel, Field


class Profile(BaseModel):
    goal: str = "startup"  # startup | portfolio | course_project
    hours_per_week: int = 15
    skills: list[str] = Field(default_factory=list)


class Idea(BaseModel):
    title: str
    description: str
    niche: Optional[str] = None
    gap_evidence_ids: list[str] = Field(default_factory=list)


class DiscoverRequest(BaseModel):
    profile: Profile = Field(default_factory=Profile)
    niche_wish: Optional[str] = None


class ValidateRequest(BaseModel):
    idea: Idea
    profile: Profile = Field(default_factory=Profile)


class AnswerRequest(BaseModel):
    answer: str


class StepTrace(BaseModel):
    step_id: str
    agent: str
    action: str
    status: str
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    error: Optional[str] = None


class RunState(BaseModel):
    run_id: str
    kind: str  # "validate" or "discover"
    status: str  # "queued", "running", "waiting_clarification", "waiting_approval", "completed", "failed"
    idea: Optional[Idea] = None
    profile: Profile = Field(default_factory=Profile)
    niche_wish: Optional[str] = None
    round: int = 0
    clarifications: list[dict[str, str]] = Field(default_factory=list)
    scores: list[dict[str, Any]] = Field(default_factory=list)
    verdict: Optional[dict[str, Any]] = None
    claim_checks: list[dict[str, Any]] = Field(default_factory=list)
    ranked_ideas: list[dict[str, Any]] = Field(default_factory=list)
    current_cost_usd: float = 0.0
    history: list[StepTrace] = Field(default_factory=list)
    error: Optional[str] = None
