import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ValidateBody(BaseModel):
    """A new idea (title and description) or one that is already stored (idea_id)."""

    idea_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    niche: str | None = Field(default=None, max_length=100)
    refresh: bool = Field(default=False, description="Skip the verdict cache")

    @model_validator(mode="after")
    def need_an_idea(self) -> "ValidateBody":
        if not self.idea_id and not (self.title and self.description):
            raise ValueError("Give idea_id, or both title and description.")
        return self


class DiscoverBody(BaseModel):
    niche_wish: str | None = Field(default=None, max_length=200)


class ApproveBody(BaseModel):
    approved: bool


class ChallengeBody(BaseModel):
    dimension: str = Field(..., max_length=100)


class WhatIfBody(BaseModel):
    changes: dict[str, float] = Field(default_factory=dict)
    revision: str | None = Field(default=None, min_length=1, max_length=2000)


class ClarifyingAnswerRequest(BaseModel):
    answer: str = Field(
        min_length=1, max_length=2000, description="Clarifying answer provided by the user"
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
