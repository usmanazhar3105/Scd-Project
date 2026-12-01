import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("validators_tracer")


class AgentTracer:
    def __init__(self) -> None:
        self.agentops_url = settings.AGENTOPS_URL.rstrip("/")
        self.in_memory_traces: list[dict[str, Any]] = []

    async def trace(
        self,
        run_id: str,
        agent_name: str,
        input_summary: str,
        output_summary: str,
        latency: float,
        cost: float,
        status: str = "completed",
    ) -> dict[str, Any]:
        """Record and dispatch scorer trace to M13 AgentOps."""
        trace_record = {
            "run_id": run_id,
            "agent_name": agent_name,
            "input_summary": input_summary[:300],
            "output_summary": output_summary[:300],
            "latency": latency,
            "cost": cost,
            "status": status,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        self.in_memory_traces.append(trace_record)

        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(f"{self.agentops_url}/traces", json=trace_record)
        except Exception as exc:
            logger.debug(f"Could not forward trace to M13 at {self.agentops_url}: {exc}")

        return trace_record


tracer = AgentTracer()
