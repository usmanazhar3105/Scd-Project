import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src import dashboard
from src.budget import BudgetEnforcer, BudgetExceeded
from src.config import settings
from src.database import (
    append_trace_to_file,
    get_db,
    get_run_traces,
    init_db,
    save_trace_record,
)
from src.drift import compute_drift
from src.metrics import (
    get_prometheus_metrics,
    increment_fallback,
    increment_injection_blocked,
    record_trace_metrics,
)
from src.schemas import (
    BudgetCheckRequest,
    BudgetCheckResponse,
    DriftRequest,
    DriftResponse,
    RunTraceResponse,
    TraceCreateResponse,
    TraceRecord,
)

logger = logging.getLogger("agentops_main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    try:
        await init_db()
        logger.info("agentops DB initialized successfully.")
    except Exception as exc:
        logger.warning("Could not auto-initialize agentops DB: %s", exc)
    yield


app = FastAPI(title="idea-validator-agentops", version="1.0.0", lifespan=lifespan)
budget_enforcer = BudgetEnforcer()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "agentops"}


@app.get("/ready")
async def ready():
    return {
        "status": "ready",
        "service": "agentops",
        "traces_dir": settings.TRACES_DIR,
    }


@app.post("/trace", response_model=TraceCreateResponse)
async def post_trace(record: TraceRecord, db: AsyncSession = Depends(get_db)):
    """Write trace record to agent_traces table and append to traces/{run_id}.jsonl file."""
    # 1. Append to .jsonl file
    append_trace_to_file(record)

    # 2. Persist to postgres agent_traces table
    await save_trace_record(db, record)

    # 3. Observe metrics
    run_cost = 0.0
    if record.tool == "verdict_computed":
        run_cost = sum(r.cost_usd for r in await get_run_traces(db, record.run_id))
    record_trace_metrics(record, run_cost)

    return TraceCreateResponse(
        status="recorded",
        run_id=record.run_id,
        step_id=record.step_id,
    )


@app.get("/runs/{run_id}/trace", response_model=RunTraceResponse)
async def get_run_trace(run_id: str, db: AsyncSession = Depends(get_db)):
    """Return all trace records for a run."""
    records = await get_run_traces(db, run_id)
    total_cost = sum(r.cost_usd for r in records)
    total_tokens = sum(r.tokens_in + r.tokens_out for r in records)
    return RunTraceResponse(
        run_id=run_id,
        traces=records,
        total_cost_usd=round(total_cost, 6),
        total_tokens=total_tokens,
    )


@app.post("/budget/check", response_model=BudgetCheckResponse)
async def check_budget_endpoint(req: BudgetCheckRequest):
    """Enforce budget for run_id."""
    try:
        curr_tokens, curr_cost = await budget_enforcer.record_usage(
            run_id=req.run_id,
            tokens_in=req.tokens,
            tokens_out=0,
            cost_usd=req.cost_usd,
        )
        _, _, exceeded = await budget_enforcer.check_budget(req.run_id)
        if exceeded:
            raise BudgetExceeded(
                run_id=req.run_id,
                current_cost=curr_cost,
                cap_cost=settings.BUDGET_CAP_USD,
                current_tokens=curr_tokens,
                cap_tokens=settings.TOKEN_CAP,
            )
        return BudgetCheckResponse(
            run_id=req.run_id,
            current_tokens=curr_tokens,
            current_cost_usd=round(curr_cost, 4),
            budget_exceeded=exceeded,
            limit_cost_usd=settings.BUDGET_CAP_USD,
            limit_tokens=settings.TOKEN_CAP,
        )
    except BudgetExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


@app.get("/metrics")
async def prometheus_metrics():
    """Return Prometheus-format metrics."""
    metrics_data, content_type = get_prometheus_metrics()
    return Response(content=metrics_data, media_type=content_type)


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(db: AsyncSession = Depends(get_db)):
    return dashboard.render(await dashboard.summary(db))


@app.post("/drift", response_model=DriftResponse)
async def drift_report(
    req: DriftRequest = DriftRequest(),
    db: AsyncSession = Depends(get_db),
):
    """Compare this week's card ingestion and verdict distribution vs last week."""
    return await compute_drift(db, weeks_back=req.weeks_back)


@app.post("/events/fallback")
async def record_fallback():
    increment_fallback()
    return {"status": "incremented"}


@app.post("/events/injection-blocked")
async def record_injection_blocked():
    increment_injection_blocked()
    return {"status": "incremented"}
