import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.enums import IdeaSourceEnum


class IdeaBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    source: IdeaSourceEnum = Field(default=IdeaSourceEnum.own)


class IdeaCreate(IdeaBase):
    user_id: uuid.UUID


class IdeaResponse(IdeaBase):
    id: uuid.UUID
    user_id: uuid.UUID
    # The newest verdict, for the history list.
    latest: dict | None = None

    model_config = ConfigDict(from_attributes=True)


class IdeaVersionBase(BaseModel):
    version: int = Field(ge=1, default=1)
    text: str = Field(
        ..., min_length=1, description="Idea text description or markdown"
    )


class IdeaVersionCreate(IdeaVersionBase):
    idea_id: uuid.UUID


class IdeaVersionResponse(IdeaVersionBase):
    id: uuid.UUID
    idea_id: uuid.UUID
    created_at: datetime
    run_id: str | None = None
    verdict: dict | None = None

    model_config = ConfigDict(from_attributes=True)
