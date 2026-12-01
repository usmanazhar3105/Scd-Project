from typing import Any

from pydantic import BaseModel, Field


class DimensionScore(BaseModel):
    dimension: str
    score: float | None = None
    confidence: float = 0.0
    evidence_ids: list[str] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = None
    rubric_version: str | None = None
    model: str | None = None


class Profile(BaseModel):
    goal: str = "startup"  # startup | portfolio | course_project
    hours_per_week: int = 10
    skills: list[str] = Field(default_factory=list)


class VerdictConfig(BaseModel):
    # Optional overrides; if absent, loaded from weights.json per profile.goal
    weights: dict[str, float] = Field(default_factory=dict)
    T_go: float | None = None
    T_no: float | None = None
    floor: float | None = None


class VerdictRequest(BaseModel):
    idea_id: str
    version: str = "1.0.0"
    scores: list[DimensionScore]
    profile: Profile = Field(default_factory=Profile)
    config: VerdictConfig = Field(default_factory=VerdictConfig)


class WhatIfRequest(BaseModel):
    idea_id: str
    version: str = "1.0.0"
    scores: list[DimensionScore]
    profile: Profile = Field(default_factory=Profile)
    config: VerdictConfig = Field(default_factory=VerdictConfig)
    # Proposed changes: { dimension: new_score }
    changes: dict[str, float] = Field(default_factory=dict)


class SensitivityResult(BaseModel):
    stability: str  # STABLE | BORDERLINE
    flipping_scenarios: list[str] = Field(default_factory=list)


class VerdictResponse(BaseModel):
    idea_id: str
    version: str
    verdict: str  # GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE
    score: float
    confidence: float
    weighted_scores: dict[str, float]
    weakest_dimension: str | None = None
    gate_failed: str | None = None
    sensitivity: SensitivityResult
    what_would_make_go: list[dict[str, Any]] = Field(default_factory=list)
    reason: str


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    presets_available: list[str]
