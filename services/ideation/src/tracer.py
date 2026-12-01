import logging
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
            "agent_name": agent_name,
            "cost": cost,
            "latency": latency,
            "status": status,
            "input_summary": record.input_summary,
            "output_summary": record.output_summary,
            "timestamp": record.timestamp.isoformat(),
        }

        # Dispatch async HTTP post to M13
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.post(f"{self.agentops_url}/traces", json=payload)
                if res.status_code in (200, 201):
                    logger.debug(f"Dispatched trace for {agent_name} to M13 (run_id: {run_id})")
        except Exception as exc:
            logger.debug(f"Could not reach M13 AgentOps at {self.agentops_url}: {exc}")

        return record


tracer = AgentTracer()
