import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.enums import VerdictEnum


class DimensionScoreBase(BaseModel):
    dimension: str = Field(..., max_length=100)
    score: float = Field(..., ge=0.0, le=100.0)
    conf: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence level between 0 and 1"
    )
    evidence: dict[str, Any] | list[Any] = Field(
        default_factory=dict, description="JSON evidence breakdown"
    )


class DimensionScoreCreate(DimensionScoreBase):
    verdict_id: uuid.UUID


class DimensionScoreResponse(DimensionScoreBase):
    id: uuid.UUID
    verdict_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)


class VerdictBase(BaseModel):
    verdict: VerdictEnum = Field(
        description="Decision verdict (GO, PIVOT, NO-GO, INSUFFICIENT_EVIDENCE)"
    )
    score: float = Field(..., ge=0.0, le=100.0, description="Overall weighted score")
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Overall confidence level"
    )


class VerdictCreate(VerdictBase):
    version_id: uuid.UUID


class VerdictResponse(VerdictBase):
    id: uuid.UUID
    version_id: uuid.UUID
    dimension_scores: list[DimensionScoreResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
