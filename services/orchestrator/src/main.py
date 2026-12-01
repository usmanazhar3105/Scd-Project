import asyncio
import json
import logging
import uuid
from typing import AsyncGenerator

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from src.config import settings
from src.schemas import (
    AnswerRequest,
    DiscoverRequest,
    RunState,
    ValidateRequest,
)
from src.state_machine import (
    RUNS,
    emit_event,
    get_run,
    save_run,
    subscribe_events,
    unsubscribe_events,
)
from src.workflows import run_discover_workflow, run_validate_workflow

logger = logging.getLogger("orchestrator_main")

app = FastAPI(title="idea-validator-orchestrator", version="1.0.0")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "orchestrator"}


@app.get("/ready")
async def ready():
    return {
        "status": "ready",
        "service": "orchestrator",
        "budget_cap_usd": settings.BUDGET_CAP_USD,
        "approval_threshold_usd": settings.APPROVAL_THRESHOLD_USD,
        "services": {
            "analyst": settings.ANALYST_URL,
            "ideation": settings.IDEATION_URL,
            "validators": settings.VALIDATORS_URL,
            "scorer": settings.SCORER_URL,
            "verdict": settings.VERDICT_URL,
            "critic": settings.CRITIC_URL,
            "agentops": settings.AGENTOPS_URL,
        },
    }


# ---------------------------------------------------------------------------
# POST /validate
# ---------------------------------------------------------------------------

@app.post("/validate")
async def start_validate(req: ValidateRequest, background_tasks: BackgroundTasks):
    run_id = f"val-{uuid.uuid4().hex[:8]}"
    state = RunState(
        run_id=run_id,
        kind="validate",
        status="queued",
        idea=req.idea,
        profile=req.profile,
    )
    save_run(state)
    background_tasks.add_task(run_validate_workflow, state)
    return {"run_id": run_id, "status": "queued"}


# ---------------------------------------------------------------------------
# POST /discover
# ---------------------------------------------------------------------------

@app.post("/discover")
async def start_discover(req: DiscoverRequest, background_tasks: BackgroundTasks):
    run_id = f"disc-{uuid.uuid4().hex[:8]}"
    state = RunState(
        run_id=run_id,
        kind="discover",
        status="queued",
        profile=req.profile,
        niche_wish=req.niche_wish,
    )
    save_run(state)
    background_tasks.add_task(run_discover_workflow, state)
    return {"run_id": run_id, "status": "queued"}


# ---------------------------------------------------------------------------
# GET /runs/{id}
# ---------------------------------------------------------------------------

@app.get("/runs/{run_id}", response_model=RunState)
async def get_run_status(run_id: str):
    state = get_run(run_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
    return state


# ---------------------------------------------------------------------------
# POST /runs/{id}/answer (Clarifications & Approval)
# ---------------------------------------------------------------------------

@app.post("/runs/{run_id}/answer")
async def answer_clarification(
    run_id: str,
    req: AnswerRequest,
    background_tasks: BackgroundTasks,
):
    state = get_run(run_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")

    if state.status == "waiting_clarification":
        if state.idea:
            state.idea.description = f"{state.idea.description} Clarification: {req.answer}"
        state.clarifications.append({"answer": req.answer, "status": "resolved"})
        state.status = "running"
        save_run(state)
        await emit_event(run_id, "clarification_answered", {"answer": req.answer})
        background_tasks.add_task(run_validate_workflow, state)
        return {"status": "resumed", "run_id": run_id}

    elif state.status == "waiting_approval":
        state.status = "running"
        save_run(state)
        await emit_event(run_id, "approval_granted", {"note": req.answer})
        background_tasks.add_task(run_validate_workflow, state)
        return {"status": "approved_and_resumed", "run_id": run_id}

    return {"status": "no_action_needed", "current_status": state.status}


# ---------------------------------------------------------------------------
# GET /runs/{id}/events (SSE Stream)
# ---------------------------------------------------------------------------

@app.get("/runs/{run_id}/events")
async def stream_run_events(run_id: str):
    state = get_run(run_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")

    q = subscribe_events(run_id)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            initial_event = json.dumps({"type": "current_state", "status": state.status})
            yield f"data: {initial_event}\n\n"

            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") in ("workflow_completed", "workflow_failed"):
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_events(run_id, q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
