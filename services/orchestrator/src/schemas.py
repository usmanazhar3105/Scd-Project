from typing import Any

from pydantic import BaseModel, Field


class Profile(BaseModel):
    goal: str = "startup"  # startup | portfolio | course_project
    hours_per_week: int = 15
    weeks_available: int = 12
    team_size: int = 1
    compute: str = "laptop"
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)


class Idea(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=4000)
    niche: str | None = None
    gap_evidence_ids: list[str] = Field(default_factory=list)


class DiscoverRequest(BaseModel):
    profile: Profile = Field(default_factory=Profile)
    niche_wish: str | None = Field(default=None, max_length=200)


class ValidateRequest(BaseModel):
    idea: Idea
    profile: Profile = Field(default_factory=Profile)
    version: int = 1


class AnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=2000)


class ApproveRequest(BaseModel):
    approved: bool


class ChallengeRequest(BaseModel):
    dimension: str


class WhatIfRequest(BaseModel):
    # Either try new scores on the engine, or apply a change to the idea.
    changes: dict[str, float] = Field(default_factory=dict)
    revision: str | None = Field(default=None, max_length=2000)


class StepTrace(BaseModel):
    step_id: str
    agent: str
    action: str
    status: str
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    retries: int = 0
    cache_hit: bool = False
    error: str | None = None


class RunState(BaseModel):
    run_id: str
    kind: str  # "validate" or "discover"
    status: str = "queued"
    idea: Idea | None = None
    profile: Profile = Field(default_factory=Profile)
    niche_wish: str | None = None
    version: int = 1
    # False for the ideas inside a Discover run: nobody can answer them.
    interactive: bool = True
    # True for a replay: recorded results only, no new calls to tools or models.
    replay: bool = False
    question: str | None = None
    clarified: bool = False
    approval: dict[str, Any] | None = None
    deep_search: str = "not_offered"  # not_offered | approved | declined | done
    scores: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    verdict: dict[str, Any] | None = None
    claim_checks: list[dict[str, Any]] = Field(default_factory=list)
    objections: list[dict[str, Any]] = Field(default_factory=list)
    ranked_ideas: list[dict[str, Any]] = Field(default_factory=list)
    current_cost_usd: float = 0.0
    history: list[StepTrace] = Field(default_factory=list)
    step_cache: dict[str, dict[str, Any]] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
