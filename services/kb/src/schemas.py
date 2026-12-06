import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SearchFilters(BaseModel):
    date_from: datetime | None = Field(default=None, description="Filter items published on or after date")
    source: str | None = Field(default=None, description="Filter by source (hackernews, github, reddit)")
    niche: str | None = Field(default=None, description="Filter by niche tag or topic")


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language search query")
    filters: SearchFilters = Field(default_factory=SearchFilters)
    top_k: int = Field(default=10, ge=1, le=50, description="Number of results to return")


class EvidenceItem(BaseModel):
    evidence_id: str
    card_id: str
    title: str = ""
    quote: str
    source: str
    url: str
    retrieved_at: datetime
    score: float | None = None
    rerank_score: float | None = None

    model_config = ConfigDict(from_attributes=True)


class SearchResponse(BaseModel):
    query: str
    results_count: int
    cached: bool = False
    evidence: list[EvidenceItem] = Field(default_factory=list)


class IngestItem(BaseModel):
    source: str = Field(..., min_length=1, max_length=50)
    url: str = Field(..., pattern=r"^https?://", max_length=1024)
    title: str = Field(..., min_length=1)
    raw_text: str = ""
    published_at: datetime | None = None


class IngestRequest(BaseModel):
    items: list[IngestItem] = Field(..., max_length=200)


class IngestResponse(BaseModel):
    added: int
    skipped: int


class CardResponse(BaseModel):
    id: uuid.UUID
    name: str
    one_liner: str
    problem: str
    customer: str
    niche_tags: list[str] = Field(default_factory=list)
    stage: str
    source: str
    url: str
    published_at: datetime | None = None
    fetched_at: datetime
    text: str

    model_config = ConfigDict(from_attributes=True)


class NicheTrendItem(BaseModel):
    niche: str
    count: int
    trend_slope: float
    growth_percentage: float


class SourceWeeklyCoverage(BaseModel):
    source: str
    week: str
    count: int


class FreshnessResponse(BaseModel):
    total_cards: int
    latest_fetch: datetime | None = None
    weekly_coverage: list[SourceWeeklyCoverage] = Field(default_factory=list)
    sources_summary: dict[str, int] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str = "healthy"


class ReadyResponse(BaseModel):
    status: str
    database: str
    redis: str
