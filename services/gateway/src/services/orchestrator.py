"""Calls to the orchestrator and to AgentOps."""

import logging
from typing import Any

import httpx
from fastapi import HTTPException, status

from src.config import settings

logger = logging.getLogger("gateway_orchestrator")


async def call(method: str, path: str, payload: Any = None, timeout: float = 120.0) -> dict:
    """Call the orchestrator. Its 4xx answers pass through to the user."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(method, f"{settings.ORCHESTRATOR_URL}{path}", json=payload)
    except httpx.HTTPError as exc:
        logger.warning("Orchestrator call %s %s failed: %s", method, path, exc)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The orchestrator is not available. Try again."
        ) from exc
    if response.status_code >= 500:
        logger.warning(
            "Orchestrator %s %s: HTTP %s %s", method, path, response.status_code, response.text[:300]
        )
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The orchestrator could not do this step.")
    if response.status_code >= 400:
        raise HTTPException(response.status_code, response.json().get("detail", "Request refused."))
    return response.json()


async def record_cache_hit(run_id: str) -> None:
    record = {
        "run_id": run_id,
        "step_id": "verdict_cache",
        "agent": "gateway",
        "kind": "tool_call",
        "tool": "verdict_cache",
        "cache_hit": True,
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(f"{settings.AGENTOPS_URL}/trace", json=record)
    except httpx.HTTPError as exc:
        logger.warning("Could not record the cache hit: %s", exc)


async def metrics() -> tuple[bytes, str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{settings.AGENTOPS_URL}/metrics")
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Metrics are not available.") from exc
    return response.content, response.headers.get("content-type", "text/plain")
