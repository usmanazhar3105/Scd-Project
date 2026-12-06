import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("validators_tracer")

MAX_FIELD = 500


class AgentTracer:
    def __init__(self) -> None:
        self.agentops_url = settings.AGENTOPS_URL.rstrip("/")
        self.in_memory_traces: list[dict[str, Any]] = []

    async def trace(
        self,
        run_id: str,
        agent: str,
        kind: str,
        tool: str,
        input_summary: str,
        output_summary: str,
        latency_ms: float,
        cost_usd: float = 0.0,
        model: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Write one trace record to M13 AgentOps."""
        record = {
            "run_id": run_id,
            "step_id": f"{agent}:{tool}",
            "parent_step": "step_validators",
            "agent": agent,
            "kind": kind,
            "tool": tool,
            "input": input_summary[:MAX_FIELD],
            "output": output_summary[:MAX_FIELD],
            "latency_ms": round(latency_ms, 1),
            "cost_usd": cost_usd,
            "model": model,
            "error": error,
            "ts": datetime.now(UTC).isoformat(),
        }
        self.in_memory_traces.append(record)
        del self.in_memory_traces[:-1000]

        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(f"{self.agentops_url}/trace", json=record)
        except Exception as exc:
            logger.warning("Could not send trace to M13: %s", exc)
        return record


tracer = AgentTracer()
