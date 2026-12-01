from typing import Any

import httpx

from src.config import settings


class ToolsClientError(Exception):
    pass


async def call_m5_fetch(url: str) -> dict[str, Any]:
    """
    Call the M5 /fetch endpoint from the tools service.
    Returns payload: { url, content, fetched_at, sanitised: bool }
    """
    tools_endpoint = f"{settings.TOOLS_SERVICE_URL.rstrip('/')}/fetch"
    payload = {"url": url}

    try:
        async with httpx.AsyncClient(timeout=settings.REQUEST_TIMEOUT) as client:
            response = await client.post(tools_endpoint, json=payload)
            if response.status_code != 200:
                raise ToolsClientError(
                    f"Tools /fetch returned HTTP {response.status_code}: {response.text}"
                )
            return response.json()
    except httpx.RequestError as exc:
        raise ToolsClientError(
            f"Network failure connecting to tools /fetch: {str(exc)}"
        ) from exc
