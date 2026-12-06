import logging
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("critic_kb_client")


async def get_card(card_id: str) -> dict[str, Any] | None:
    """Fetch a full card from KB service. Returns None on failure."""
    url = f"{settings.KB_SERVICE_URL}/cards/{card_id}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                return resp.json()
            logger.warning("KB /cards/%s returned %s", card_id, resp.status_code)
    except Exception as exc:
        logger.warning("Failed to fetch card %s from KB: %s", card_id, exc)
    return None


async def get_cards_text(evidence_ids: list[str]) -> str:
    """
    Fetch the cards behind the evidence ids, one line for each id that was read.
    An id has the form card_id#chunk. Return "" when no card could be read.
    """
    parts: list[str] = []
    for eid in evidence_ids:
        card = await get_card(eid.split("#")[0])
        if card:
            text = card.get("text") or card.get("one_liner") or ""
            name = card.get("name") or ""
            parts.append(f"[{eid}]: {name} {text}".replace("\n", " "))
    return "\n".join(parts)
