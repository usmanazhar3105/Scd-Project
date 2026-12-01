from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class TraceRecord(BaseModel):
    run_id: str
    step_id: str
    parent_step: Optional[str] = None
    agent: str
    kind: str = "llm"  # llm, tool, system, human
    tool: Optional[str] = None
    input: Any = None
    output: Any = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    retries: int = 0
    model: Optional[str] = None
    cache_hit: bool = False
    error: Optional[str] = None
    ts: Optional[datetime] = None


class TraceCreateResponse(BaseModel):
    status: str = "recorded"
    run_id: str
    step_id: str


class RunTraceResponse(BaseModel):
    run_id: str
    traces: list[TraceRecord]
    total_cost_usd: float
    total_tokens: int


class BudgetCheckRequest(BaseModel):
    run_id: str
    tokens: int = 0
    cost_usd: float = 0.0


class BudgetCheckResponse(BaseModel):
    run_id: str
    current_tokens: int
    current_cost_usd: float
    budget_exceeded: bool
    limit_cost_usd: float
    limit_tokens: int


class DriftRequest(BaseModel):
    weeks_back: int = 1


class DriftResponse(BaseModel):
    period_start: str
    period_end: str
    cards_added_this_week: dict[str, int]
    cards_added_last_week: dict[str, int]
    source_growth_rate: dict[str, float]
    niche_coverage_change: dict[str, Any]
    verdict_distribution_shift: dict[str, float]
