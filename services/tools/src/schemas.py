from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class FetchRequest(BaseModel):
    url: HttpUrl = Field(..., description="Target URL to fetch from allowed domains")


class FetchResponse(BaseModel):
    url: str
    content: str
    fetched_at: datetime
    sanitised: bool

    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str = "healthy"


class ReadyResponse(BaseModel):
    status: str
    redis: str
    mode: str = "production"
