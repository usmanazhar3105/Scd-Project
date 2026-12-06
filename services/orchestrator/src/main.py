import asyncio
import json
import uuid
from collections.abc import AsyncGenerator

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from src import clients
from src.config import settings
from src.schemas import (
    AnswerRequest,
    ApproveRequest,
    ChallengeRequest,
    DiscoverRequest,
    RunState,
    ValidateRequest,
    WhatIfRequest,
)
from src.state_machine import (
    TERMINAL,
    decision,
    get_run,
    save_run,
    subscribe_events,
    unsubscribe_events,
)
from src.workflows import (
    challenge,
    run_discover_workflow,
    run_validate_workflow,
    what_if,
)

app = FastAPI(title="idea-validator-orchestrator", version="2.0.0")

# Internal bookkeeping that a caller does not need.
HIDDEN = {"step_cache", "events"}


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
    }


@app.get("/versions")
async def versions():
    try:
        return await clients.service_versions()
    except clients.ServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


async def _find(run_id: str) -> RunState:
    state = await get_run(run_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
    return state


def _public(state: RunState) -> dict:
    return state.model_dump(exclude=HIDDEN)


def _new_validate_run(req: ValidateRequest) -> RunState:
    return RunState(
        run_id=f"val-{uuid.uuid4().hex[:12]}",
        kind="validate",
        idea=req.idea,
        profile=req.profile,
        version=req.version,
    )


@app.post("/validate")
async def start_validate(req: ValidateRequest, background_tasks: BackgroundTasks):
    state = _new_validate_run(req)
    await save_run(state)
    background_tasks.add_task(run_validate_workflow, state)
    return {"run_id": state.run_id, "status": state.status}


@app.post("/discover")
async def start_discover(req: DiscoverRequest, background_tasks: BackgroundTasks):
    state = RunState(
        run_id=f"disc-{uuid.uuid4().hex[:12]}",
        kind="discover",
        profile=req.profile,
        niche_wish=req.niche_wish,
    )
    await save_run(state)
    background_tasks.add_task(run_discover_workflow, state)
    return {"run_id": state.run_id, "status": state.status}


@app.get("/runs/{run_id}")
async def get_run_status(run_id: str):
    return _public(await _find(run_id))


@app.post("/runs/{run_id}/answer")
async def answer_clarification(
    run_id: str, req: AnswerRequest, background_tasks: BackgroundTasks
):
    state = await _find(run_id)
    if state.status != "waiting_clarification":
        raise HTTPException(status_code=409, detail="This run has no open question.")
    assert state.idea is not None
    state.idea.description = f"{state.idea.description}\n{req.answer}"[:4000]
    state.clarified = True
    state.question = None
    await decision(state, "clarification_answered", {"answer": req.answer})
    background_tasks.add_task(run_validate_workflow, state)
    return {"run_id": run_id, "status": "resumed"}


@app.post("/runs/{run_id}/approve")
async def approve(run_id: str, req: ApproveRequest, background_tasks: BackgroundTasks):
    state = await _find(run_id)
    if state.status != "waiting_approval":
        raise HTTPException(status_code=409, detail="This run is not waiting for approval.")
    state.deep_search = "approved" if req.approved else "declined"
    state.approval = None
    await decision(state, "approval_decided", {"approved": req.approved})
    background_tasks.add_task(run_validate_workflow, state)
    return {"run_id": run_id, "status": "resumed", "approved": req.approved}


def _require_completed_validate(state: RunState) -> None:
    if state.kind != "validate" or state.status != "completed" or not state.verdict:
        raise HTTPException(status_code=409, detail="The run has no verdict yet.")


@app.post("/runs/{run_id}/challenge")
async def challenge_run(run_id: str, req: ChallengeRequest):
    state = await _find(run_id)
    _require_completed_validate(state)
    try:
        outcome = await challenge(state, req.dimension)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"outcome": outcome, "run": _public(state)}


@app.post("/runs/{run_id}/whatif")
async def what_if_run(
    run_id: str, req: WhatIfRequest, background_tasks: BackgroundTasks
):
    state = await _find(run_id)
    _require_completed_validate(state)
    if req.revision:
        assert state.idea is not None
        # Applying a change runs the scorers and the engine again: a new version.
        new_state = _new_validate_run(
            ValidateRequest(
                idea=state.idea.model_copy(
                    update={"description": f"{state.idea.description}\n{req.revision}"[:4000]}
                ),
                profile=state.profile,
                version=state.version + 1,
            )
        )
        await save_run(new_state)
        background_tasks.add_task(run_validate_workflow, new_state)
        return {"run_id": new_state.run_id, "version": new_state.version}
    if not req.changes:
        raise HTTPException(status_code=422, detail="Give changes or a revision.")
    try:
        return {"preview": await what_if(state, req.changes)}
    except clients.ServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/runs/{run_id}/events")
async def stream_run_events(run_id: str):
    state = await _find(run_id)
    queue = subscribe_events(state)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            first = {"type": "current_state", "run_id": run_id, "data": {"status": state.status}}
            yield f"data: {json.dumps(first)}\n\n"
            while True:
                if queue.empty() and state.status in TERMINAL:
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield f"data: {json.dumps(event, default=str)}\n\n"
        finally:
            unsubscribe_events(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
