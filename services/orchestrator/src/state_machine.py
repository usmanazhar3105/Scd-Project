import asyncio
import logging
import time
from collections.abc import Callable, Coroutine
from typing import Any

import httpx

from src.config import settings
from src.schemas import RunState, StepTrace

logger = logging.getLogger("orchestrator_statemachine")

# In-memory runs store and event subscriber queues
RUNS: dict[str, RunState] = {}
EVENT_SUBSCRIBERS: dict[str, list[asyncio.Queue]] = {}


def get_run(run_id: str) -> RunState | None:
    return RUNS.get(run_id)


def save_run(state: RunState) -> None:
    RUNS[state.run_id] = state


async def emit_event(run_id: str, event_type: str, data: dict[str, Any]) -> None:
    """Publish an SSE event to all connected listeners for this run."""
    payload = {"type": event_type, "run_id": run_id, "timestamp": time.time(), "data": data}
    queues = EVENT_SUBSCRIBERS.get(run_id, [])
    for q in queues:
        await q.put(payload)


def subscribe_events(run_id: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    EVENT_SUBSCRIBERS.setdefault(run_id, []).append(q)
    return q


def unsubscribe_events(run_id: str, q: asyncio.Queue) -> None:
    if run_id in EVENT_SUBSCRIBERS and q in EVENT_SUBSCRIBERS[run_id]:
        EVENT_SUBSCRIBERS[run_id].remove(q)


async def trace_to_m13(
    run_id: str,
    step_id: str,
    agent: str,
    kind: str,
    action: str,
    latency_ms: float,
    cost_usd: float = 0.0,
    error: str | None = None,
    output: Any = None,
) -> None:
    """Send trace event to AgentOps service (M13)."""
    payload = {
        "run_id": run_id,
        "step_id": step_id,
        "agent": agent,
        "kind": kind,
        "tool": action,
        "latency_ms": latency_ms,
        "cost_usd": cost_usd,
        "error": error,
        "output": output,
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(f"{settings.AGENTOPS_URL}/trace", json=payload)
    except Exception as exc:
        logger.debug("Failed to record trace to M13: %s", exc)


async def execute_step_with_retry(
    run_state: RunState,
    step_id: str,
    agent: str,
    action: str,
    coro_func: Callable[[], Coroutine[Any, Any, Any]],
    estimated_step_cost: float = 0.02,
) -> Any:
    """Execute a step with retry (max 2 retries, exponential backoff) and timeout."""
    # Check budget cap
    if run_state.current_cost_usd + estimated_step_cost > settings.BUDGET_CAP_USD:
        err_msg = f"Budget exceeded: current ${run_state.current_cost_usd:.4f} + ${estimated_step_cost:.4f} > ${settings.BUDGET_CAP_USD:.2f}"
        run_state.status = "failed"
        run_state.error = err_msg
        await emit_event(run_state.run_id, "step_failed", {"step_id": step_id, "error": err_msg})
        raise RuntimeError(err_msg)

    # Check approval threshold ($0.10)
    if run_state.current_cost_usd + estimated_step_cost > settings.APPROVAL_THRESHOLD_USD:
        # Check with M12 approval-required if not already approved
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                appr_resp = await client.post(
                    f"{settings.CRITIC_URL}/approval-required",
                    json={"estimated_cost": run_state.current_cost_usd + estimated_step_cost},
                )
                if appr_resp.status_code == 200 and appr_resp.json().get("requires_approval"):
                    run_state.status = "waiting_approval"
                    await emit_event(
                        run_state.run_id,
                        "approval_required",
                        {"cost": run_state.current_cost_usd + estimated_step_cost},
                    )
        except Exception:
            pass

    start_time = time.time()
    last_error = None

    for attempt in range(settings.MAX_RETRIES + 1):
        try:
            result = await asyncio.wait_for(
                coro_func(), timeout=settings.STEP_TIMEOUT_SECONDS
            )
            elapsed_ms = (time.time() - start_time) * 1000.0
            run_state.current_cost_usd += estimated_step_cost

            step_trace = StepTrace(
                step_id=step_id,
                agent=agent,
                action=action,
                status="completed",
                cost_usd=estimated_step_cost,
                latency_ms=elapsed_ms,
            )
            run_state.history.append(step_trace)
            await emit_event(
                run_state.run_id,
                "step_completed",
                {"step_id": step_id, "agent": agent, "action": action, "result": result},
            )
            await trace_to_m13(
                run_id=run_state.run_id,
                step_id=step_id,
                agent=agent,
                kind="orchestrator",
                action=action,
                latency_ms=elapsed_ms,
                cost_usd=estimated_step_cost,
                output=result,
            )
            return result
        except Exception as exc:
            last_error = str(exc)
            logger.warning(
                "Step %s (attempt %d/%d) failed: %s",
                step_id,
                attempt + 1,
                settings.MAX_RETRIES + 1,
                exc,
            )
            if attempt < settings.MAX_RETRIES:
                await asyncio.sleep(0.5 * (2**attempt))

    elapsed_ms = (time.time() - start_time) * 1000.0
    step_trace = StepTrace(
        step_id=step_id,
        agent=agent,
        action=action,
        status="failed",
        latency_ms=elapsed_ms,
        error=last_error,
    )
    run_state.history.append(step_trace)
    await emit_event(
        run_state.run_id,
        "step_failed",
        {"step_id": step_id, "agent": agent, "error": last_error},
    )
    await trace_to_m13(
        run_id=run_state.run_id,
        step_id=step_id,
        agent=agent,
        kind="orchestrator",
        action=action,
        latency_ms=elapsed_ms,
        error=last_error,
    )
    raise RuntimeError(f"Step {step_id} failed after retries: {last_error}")
