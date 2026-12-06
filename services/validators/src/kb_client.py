import logging
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("validators_kb_client")


class KBError(RuntimeError):
    """The knowledge base could not answer. This is not the same as no evidence."""


class KBClient:
    def __init__(self) -> None:
        self.kb_url = settings.KB_SERVICE_URL.rstrip("/")

    async def search(
        self,
        query: str,
        niche: str | None = None,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Search M6. If a niche filter finds nothing, search again without it.
        """
        items = await self._search(query, niche, top_k)
        if not items and niche:
            items = await self._search(query, None, top_k)
        return items

    async def _search(
        self, query: str, niche: str | None, top_k: int
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"query": query[:1000], "top_k": top_k}
        if niche:
            payload["filters"] = {"niche": niche}
        try:
            async with httpx.AsyncClient(timeout=settings.KB_TIMEOUT_SECONDS) as client:
                res = await client.post(f"{self.kb_url}/search", json=payload)
                res.raise_for_status()
        except httpx.HTTPError as exc:
            raise KBError(f"Knowledge base search failed: {exc}") from exc
        return res.json().get("evidence", [])


kb_client = KBClient()
