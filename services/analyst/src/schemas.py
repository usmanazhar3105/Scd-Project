import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ClusterItem(BaseModel):
    id: uuid.UUID
    cluster_id: int
    name: str
    tags: list[str] = Field(default_factory=list)
    card_count: int
    card_ids: list[str] = Field(default_factory=list)


class ClusterResponse(BaseModel):
    status: str
    total_cards: int
    total_clusters: int
    clusters: list[ClusterItem]


class MonthlyLaunchCount(BaseModel):
    month: str
    count: int


class NicheTrend(BaseModel):
    niche: str
    cluster_id: int
    trend_slope: float
    status: str  # "rising", "flat", "saturated"
    monthly_counts: list[MonthlyLaunchCount]


class TrendsResponse(BaseModel):
    status: str
    total_niches: int
    niches: list[NicheTrend]


class GapItem(BaseModel):
    niche: str
    gap_description: str
    supporting_card_ids: list[str]


class GapsResponse(BaseModel):
    total_gaps: int
    gaps: list[GapItem]


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    database: str
    scheduler: str
    timestamp: datetime
