from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ScoutName(str, Enum):
    hackernews = "hackernews"
    github = "github"
    reddit = "reddit"


class RawItem(BaseModel):
    source: str = Field(
        ..., description="Source platform: hackernews, github, or reddit"
    )
    url: str = Field(..., description="Original URL of the item or discussion")
    title: str = Field(..., description="Item title or repository name")
    raw_text: str = Field(
        ..., description="Body text, selftext, description, or metrics"
    )
    published_at: str | None = Field(
        default=None, description="ISO timestamp of publication"
    )
    fetched_at: str = Field(..., description="ISO timestamp when item was fetched")

    model_config = ConfigDict(from_attributes=True)


class ScoutTriggerRequest(BaseModel):
    scout: ScoutName = Field(
        ..., description="Scout name to trigger ('hackernews', 'github', 'reddit')"
    )
    limit: int = Field(default=10, ge=1, le=50, description="Max items to fetch")
    query: str = Field(default="", max_length=200, description="Search words. Empty means the newest items")
    background: bool = Field(
        default=False, description="Whether to run extraction as a background task"
    )


class ScoutTriggerResponse(BaseModel):
    status: str = "completed"
    scout: str
    items_count: int
    queue_key: str
    items: list[RawItem] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str = "healthy"


class ReadyResponse(BaseModel):
    status: str
    redis: str
    tools_service: str
