import logging
import uuid
from datetime import UTC, datetime

import httpx

from src.config import settings
from src.schemas import TraceRecord

logger = logging.getLogger("agentops_tracer")


class AgentTracer:
    def __init__(self) -> None:
        self.agentops_url = settings.AGENTOPS_URL.rstrip("/")
        self.in_memory_traces: list[TraceRecord] = []

    async def trace(
        self,
        run_id: str,
        agent_name: str,
        input_summary: str,
        output_summary: str,
        latency: float,
        cost: float,
        status: str = "completed",
    ) -> TraceRecord:
        """
        Record and dispatch trace to M13 AgentOps service.
        Falls back to local persistence if M13 is unreachable.
        """
        record = TraceRecord(
            run_id=run_id,
            agent_name=agent_name,
            input_summary=input_summary[:300],
            output_summary=output_summary[:300],
            latency=latency,
            cost=cost,
            status=status,
            timestamp=datetime.now(UTC),
        )

        self.in_memory_traces.append(record)

        payload = {
            "run_id": run_id,
            "step_id": uuid.uuid4().hex,
            "agent": agent_name,
            "input": record.input_summary,
            "output": record.output_summary,
            "cost_usd": cost,
            "latency_ms": round(latency * 1000, 1),
            "error": None if status == "completed" else status,
            "ts": record.timestamp.isoformat(),
        }

        # A trace that cannot be sent must not stop the run, but it must be visible.
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.post(f"{self.agentops_url}/trace", json=payload)
                res.raise_for_status()
        except Exception as exc:
            logger.warning(f"Could not send a trace to {self.agentops_url}: {exc}")

        return record


tracer = AgentTracer()
