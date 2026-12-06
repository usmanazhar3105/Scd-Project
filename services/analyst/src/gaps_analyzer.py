import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.clusterer import cluster_cards_by_niche
from src.config import settings
from src.models import Card, Niche
from src.schemas import GapItem, GapsResponse
from src.trends_engine import compute_niche_trends

logger = logging.getLogger("analyst_gaps")

COMPLAINT_PATTERN = re.compile(r"\b(problem|pain|slow|broken)\b", re.IGNORECASE)


def card_has_complaints(card: Card) -> bool:
    """Check if card mentions 'problem', 'pain', 'slow', or 'broken'."""
    text_corpus = f"{card.problem or ''} {card.one_liner or ''} {card.text or ''}"
    return bool(COMPLAINT_PATTERN.search(text_corpus))


async def detect_market_gaps(db: AsyncSession) -> GapsResponse:
    """
    Returns niches where:
    - High complaint volume (cards mentioning 'problem', 'pain', 'slow', 'broken')
    - Low recent launches (trend_slope < 0.1)
    Returns: list of { niche, gap_description, supporting_card_ids }
    """
    niches_res = await db.execute(select(Niche))
    niches = niches_res.scalars().all()

    if not niches:
        # The weekly job has not run yet.
        await cluster_cards_by_niche(db)
        await compute_niche_trends(db)
        niches = (await db.execute(select(Niche))).scalars().all()
    if not niches:
        return GapsResponse(total_gaps=0, gaps=[])

    cards_res = await db.execute(select(Card))
    all_cards = cards_res.scalars().all()
    cards_by_id = {str(c.id): c for c in all_cards}

    gap_items: list[GapItem] = []

    for niche in niches:
        # Check condition 1: Low recent launches (trend_slope < 0.1)
        if niche.trend_slope >= settings.GAP_MAX_SLOPE:
            continue

        niche_card_ids = niche.card_ids or []
        niche_cards = [cards_by_id[cid] for cid in niche_card_ids if cid in cards_by_id]

        # Check condition 2: High complaint volume
        complaint_card_ids: list[str] = []
        complaint_snippets: list[str] = []

        for card in niche_cards:
            if card_has_complaints(card):
                complaint_card_ids.append(str(card.id))
                if card.problem and len(complaint_snippets) < 3:
                    complaint_snippets.append(card.problem[:120])

        if len(complaint_card_ids) >= settings.GAP_MIN_COMPLAINTS:
            # Update niche record with complaint count
            niche.complaint_count = len(complaint_card_ids)
            db.add(niche)

            sample_text = f" Observed pain points: '{'; '.join(complaint_snippets)}'" if complaint_snippets else ""
            desc = (
                f"Elevated complaint volume ({len(complaint_card_ids)} cards with reported pain points) "
                f"coupled with low launch momentum (trend slope {niche.trend_slope:.3f} < {settings.GAP_MAX_SLOPE}).{sample_text}"
            )

            gap_items.append(
                GapItem(
                    niche=niche.name,
                    gap_description=desc,
                    supporting_card_ids=complaint_card_ids,
                )
            )

    await db.commit()

    return GapsResponse(
        total_gaps=len(gap_items),
        gaps=gap_items,
    )
