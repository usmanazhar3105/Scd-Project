from typing import Annotated, Any

from pydantic import BaseModel, Field


class DimensionScore(BaseModel):
    dimension: str
    score: float | None = Field(default=None, ge=0.0, le=5.0)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = None
    rubric_version: str | None = None
    model: str | None = None


class EvidenceItem(BaseModel):
    """One retrieved item. The evidence gate counts these, not the id text."""

    evidence_id: str
    card_id: str | None = None
    source: str  # platform, for example "hackernews"
    url: str | None = None
    quote: str | None = None


class Profile(BaseModel):
    goal: str = "startup"  # startup | portfolio | course_project
    hours_per_week: int = 10
    weeks_available: int = 12
    team_size: int = 1
    skills: list[str] = Field(default_factory=list)


class VerdictConfig(BaseModel):
    # Optional overrides; if absent, loaded from weights.json per profile.goal
    weights: dict[str, float] = Field(default_factory=dict)
    T_go: float | None = None
    T_no: float | None = None
    floor: float | None = None


class Objection(BaseModel):
    """A skeptic objection. Only accepted (evidence-backed) ones change a score."""

    dimension: str
    accepted: bool = False
    text: str = ""
    evidence_ids: list[str] = Field(default_factory=list)


class VerdictRequest(BaseModel):
    idea_id: str
    version: int = 1
    run_id: str | None = None
    scores: list[DimensionScore]
    evidence: list[EvidenceItem] = Field(default_factory=list)
    objections: list[Objection] = Field(default_factory=list)
    profile: Profile = Field(default_factory=Profile)
    config: VerdictConfig = Field(default_factory=VerdictConfig)


class WhatIfRequest(VerdictRequest):
    # Proposed changes: { dimension: new_score }
    changes: dict[str, Annotated[float, Field(ge=0.0, le=5.0)]] = Field(
        default_factory=dict
    )


class SensitivityResult(BaseModel):
    runs: int = 0
    flipped: int = 0
    flips: list[str] = Field(default_factory=list)


class Suggestion(BaseModel):
    change: str
    dimension: str | None = None
    current_score: float | None = None
    target_score: float | None = None
    new_score: float | None = None
    new_verdict: str | None = None


class VerdictResponse(BaseModel):
    idea_id: str
    version: int
    run_id: str | None = None
    verdict: str  # GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE
    stability: str = "STABLE"  # STABLE | BORDERLINE
    score: float
    confidence: float
    gates: dict[str, str]
    gate_failed: str | None = None
    weights: dict[str, float]  # percent, adds to 100
    thresholds: dict[str, float]
    scores: list[DimensionScore]
    weighted_scores: dict[str, float]
    weakest_dimension: str | None = None
    what_would_make_go: list[Suggestion] = Field(default_factory=list)
    sensitivity: SensitivityResult = Field(default_factory=SensitivityResult)
    missing: list[str] = Field(default_factory=list)
    versions: dict[str, str]
    reason: str


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    presets_available: list[str]
    weights_version: str
