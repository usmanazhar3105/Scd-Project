import httpx

from src.config import settings
from src.errors import UpstreamError
from src.schemas import GapInput


class KBClient:
    def __init__(self) -> None:
        self.kb_url = settings.KB_SERVICE_URL.rstrip("/")
        self.analyst_url = settings.ANALYST_SERVICE_URL.rstrip("/")

    async def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.request(method, url, **kwargs)
                res.raise_for_status()
                return res.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError(f"{url} did not answer: {exc}") from exc

    async def fetch_market_gaps(self) -> list[GapInput]:
        """Fetch identified market gaps from M7 Analyst service."""
        data = await self._request("GET", f"{self.analyst_url}/gaps")
        return [GapInput(**g) for g in data.get("gaps", [])]

    async def _search(self, query: str, niche: str | None) -> list[dict]:
        payload = {"query": query, "top_k": 5, "filters": {"niche": niche} if niche else None}
        data = await self._request("POST", f"{self.kb_url}/search", json=payload)
        return data.get("evidence", [])

    async def search_complaints(self, query: str, niche: str | None = None) -> list[dict]:
        """Search KB for pain points, complaints, and missing features."""
        return await self._search(f"{query} pain problem broken slow missing", niche)

    async def search_counter_evidence(self, title: str, niche: str | None = None) -> list[dict]:
        """Search KB for counter-evidence, competing tools, and incumbents."""
        return await self._search(f"{title} alternative incumbent competition platform", niche)


def evidence_id(item: dict) -> str:
    return item.get("evidence_id") or item["card_id"]


kb_client = KBClient()
