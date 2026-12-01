import logging
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("validators_kb_client")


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
        Search KB service via POST /search.
        Returns list of evidence items: { evidence_id, card_id, quote, source, url, retrieved_at }
        """
        payload: dict[str, Any] = {
            "query": query,
            "top_k": top_k,
        }
        if niche:
            payload["filters"] = {"niche": niche}

        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.post(f"{self.kb_url}/search", json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return data.get("evidence", [])
        except Exception as exc:
            logger.debug(f"KB search request failed at {self.kb_url}: {exc}")

        return []


kb_client = KBClient()
