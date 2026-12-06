"""Run storage, allowed state changes, events, tracing and the step runner."""

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime
from typing import Any

from src import clients
from src.config import settings
from src.schemas import RunState, StepTrace

logger = logging.getLogger("orchestrator_statemachine")

TRANSITIONS: dict[str, set[str]] = {
    "queued": {"running", "failed"},
    "running": {"waiting_clarification", "waiting_approval", "completed", "failed"},
    "waiting_clarification": {"running", "failed"},
    "waiting_approval": {"running", "failed"},
    "completed": set(),
    "failed": set(),
}
TERMINAL = {"completed", "failed"}
MAX_EVENTS = 500

RUNS: dict[str, RunState] = {}
EVENT_SUBSCRIBERS: dict[str, list[asyncio.Queue]] = {}


class InvalidTransition(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------


def _redis() -> Any:
    if not settings.REDIS_URL:
        return None
    from redis.asyncio import Redis

    return Redis.from_url(settings.REDIS_URL, decode_responses=True)


async def save_run(state: RunState) -> None:
    RUNS[state.run_id] = state
    client = _redis()
    if client is None:
        return
    try:
        async with client:
            await client.set(f"run:{state.run_id}", state.model_dump_json(), ex=86400 * 7)
    except Exception as exc:
        logger.warning("Could not save run %s to Redis: %s", state.run_id, exc)


async def get_run(run_id: str) -> RunState | None:
    if run_id in RUNS:
        return RUNS[run_id]
    client = _redis()
    if client is None:
        return None
    try:
        async with client:
            raw = await client.get(f"run:{run_id}")
    except Exception as exc:
        logger.warning("Could not read run %s from Redis: %s", run_id, exc)
        return None
    if not raw:
        return None
    RUNS[run_id] = RunState.model_validate_json(raw)
    return RUNS[run_id]


async def set_status(state: RunState, status: str) -> None:
    if status not in TRANSITIONS[state.status]:
        raise InvalidTransition(f"A run cannot go from {state.status} to {status}.")
    state.status = status
    await save_run(state)


# ---------------------------------------------------------------------------
# Events and traces
# ---------------------------------------------------------------------------


async def emit_event(state: RunState, event_type: str, data: dict[str, Any]) -> None:
    """Publish an event to listeners. Late listeners get the stored events."""
    event = {
        "type": event_type,
        "run_id": state.run_id,
        "timestamp": time.time(),
        "spend_usd": round(state.current_cost_usd, 6),
        "data": data,
    }
    state.events.append(event)
    del state.events[:-MAX_EVENTS]
    for queue in EVENT_SUBSCRIBERS.get(state.run_id, []):
        queue.put_nowait(event)


def subscribe_events(state: RunState) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue()
    for event in state.events:
        queue.put_nowait(event)
    EVENT_SUBSCRIBERS.setdefault(state.run_id, []).append(queue)
    return queue


def unsubscribe_events(run_id: str, queue: asyncio.Queue) -> None:
    listeners = EVENT_SUBSCRIBERS.get(run_id, [])
    if queue in listeners:
        listeners.remove(queue)
    if not listeners:
        EVENT_SUBSCRIBERS.pop(run_id, None)


async def trace(
    state: RunState,
    step_id: str,
    agent: str,
    kind: str,
    tool: str,
    *,
    input_data: Any = None,
    output: Any = None,
    latency_ms: float = 0.0,
    cost_usd: float = 0.0,
    retries: int = 0,
    cache_hit: bool = False,
    error: str | None = None,
) -> None:
    """Write one record to M13. A lost trace does not stop the run."""
    record = {
        "run_id": state.run_id,
        "step_id": step_id,
        "agent": agent,
        "kind": kind,
        "tool": tool,
        "input": input_data,
        "output": output,
        "latency_ms": latency_ms,
        "cost_usd": cost_usd,
        "retries": retries,
        "cache_hit": cache_hit,
        "error": error,
        "ts": datetime.now(UTC).isoformat(),
    }
    try:
        await clients.send_trace(record)
    except Exception as exc:
        logger.warning("Could not record trace in M13: %s", exc)


async def decision(state: RunState, name: str, detail: dict[str, Any]) -> None:
    await emit_event(state, name, detail)
    await trace(state, name, "orchestrator", "decision", name, output=detail)


# ---------------------------------------------------------------------------
# Step runner
# ---------------------------------------------------------------------------


def input_key(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


async def execute_step(
    state: RunState,
    step_id: str,
    agent: str,
    action: str,
    inputs: Any,
    call: Callable[[], Coroutine[Any, Any, Any]],
    *,
    estimated_cost: float = 0.0,
    timeout: float | None = None,
) -> Any:
    """
    Run one step with a timeout and retries. A step whose input did not change
    returns its earlier result. A failed step raises after the last retry.
    """
    key = input_key(inputs)
    cached = state.step_cache.get(step_id)
    if cached and (state.replay or cached["key"] == key):
        state.history.append(
            StepTrace(step_id=step_id, agent=agent, action=action, status="reused", cache_hit=True)
        )
        await emit_event(state, "step_reused", {"step": step_id, "agent": agent, "tool": action})
        await trace(state, step_id, agent, "tool_call", action, cache_hit=True)
        return cached["result"]

    # The verdict engine is free and has fixed rules, so a replay runs it again.
    if state.replay and step_id != "verdict":
        raise RuntimeError(f"Replay has no recorded result for step {step_id}.")

    if state.current_cost_usd + estimated_cost > settings.BUDGET_CAP_USD:
        raise BudgetExceeded(
            f"Budget exceeded: spent ${state.current_cost_usd:.4f}, the next step needs about "
            f"${estimated_cost:.4f}, and the cap is ${settings.BUDGET_CAP_USD:.2f}."
        )

    await emit_event(state, "step_started", {"step": step_id, "agent": agent, "tool": action})
    start = time.perf_counter()
    error = ""
    attempt = 0
    for attempt in range(settings.MAX_RETRIES + 1):
        try:
            result = await asyncio.wait_for(call(), timeout or settings.STEP_TIMEOUT_SECONDS)
            break
        except Exception as exc:
            error = str(exc) or type(exc).__name__
            logger.warning("Step %s attempt %d failed: %s", step_id, attempt + 1, error)
            if not getattr(exc, "retryable", True) or attempt == settings.MAX_RETRIES:
                latency = (time.perf_counter() - start) * 1000
                state.history.append(
                    StepTrace(
                        step_id=step_id, agent=agent, action=action, status="failed",
                        latency_ms=latency, retries=attempt, error=error,
                    )
                )
                await emit_event(state, "step_failed", {"step": step_id, "agent": agent, "error": error})
                await trace(
                    state, step_id, agent, "tool_call", action,
                    latency_ms=latency, retries=attempt, error=error,
                )
                raise RuntimeError(f"Step {step_id} failed: {error}") from exc
            await asyncio.sleep(settings.RETRY_BASE_SECONDS * 2**attempt)

    latency = (time.perf_counter() - start) * 1000
    cost = result.get("cost_usd", 0.0) if isinstance(result, dict) else 0.0
    state.current_cost_usd += cost
    state.step_cache[step_id] = {"key": key, "result": result}
    state.history.append(
        StepTrace(
            step_id=step_id, agent=agent, action=action, status="completed",
            cost_usd=cost, latency_ms=latency, retries=attempt,
        )
    )
    await emit_event(state, "step_completed", {"step": step_id, "agent": agent, "tool": action})
    await trace(
        state, step_id, agent, "tool_call", action,
        input_data=inputs, output=result, latency_ms=latency, cost_usd=cost, retries=attempt,
    )
    await save_run(state)
    return result
