import logging
from collections import defaultdict
from datetime import UTC, datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.models import Card, Niche
from src.schemas import MonthlyLaunchCount, NicheTrend, TrendsResponse

logger = logging.getLogger("analyst_trends")


def calculate_linear_slope(monthly_counts: list[int]) -> float:
    """
    Fit a linear slope through sequential monthly launch counts using least squares.
    """
    if len(monthly_counts) < 2:
        return 0.0

    x = np.arange(len(monthly_counts), dtype=float)
    y = np.array(monthly_counts, dtype=float)

    # Standard least squares slope
    x_mean = np.mean(x)
    y_mean = np.mean(y)
    denominator = np.sum((x - x_mean) ** 2)

    if denominator == 0:
        return 0.0

    slope = float(np.sum((x - x_mean) * (y - y_mean)) / denominator)
    return round(slope, 3)


def monthly_series(monthly: dict[str, int], window: int = 12) -> list[int]:
    """Counts for each month up to the latest one, at most `window`, with zeros kept."""
    if not monthly:
        return []
    numbers = {int(k[:4]) * 12 + int(k[5:]) - 1: v for k, v in monthly.items()}
    last = max(numbers)
    first = max(min(numbers), last - window + 1)
    return [numbers.get(n, 0) for n in range(first, last + 1)]


def determine_trend_label(slope: float) -> str:
    """
    Label trend as rising, saturated, or flat based on configured thresholds.
    """
    if slope >= settings.SLOPE_RISING_THRESHOLD:
        return "rising"
    if slope <= settings.SLOPE_SATURATED_THRESHOLD:
        return "saturated"
    return "flat"


async def compute_niche_trends(db: AsyncSession) -> TrendsResponse:
    """
    For each niche, compute monthly launch counts from card published_at,
    fit a linear slope, and label as rising/flat/saturated.
    """
    # Load all niches
    niches_res = await db.execute(select(Niche))
    niches = niches_res.scalars().all()

    if not niches:
        return TrendsResponse(
            status="no_niches_found",
            total_niches=0,
            niches=[],
        )

    # Load all cards to index by ID
    cards_res = await db.execute(select(Card))
    all_cards = cards_res.scalars().all()
    cards_by_id: dict[str, Card] = {str(c.id): c for c in all_cards}

    niche_trends: list[NicheTrend] = []

    for niche in niches:
        # Get cards in this niche
        niche_card_ids = niche.card_ids or []
        niche_cards = [cards_by_id[cid] for cid in niche_card_ids if cid in cards_by_id]

        monthly_map: dict[str, int] = defaultdict(int)

        for card in niche_cards:
            dt = card.published_at or card.fetched_at or datetime.now(UTC)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            month_key = dt.strftime("%Y-%m")
            monthly_map[month_key] += 1

        # Sort months chronologically
        sorted_months = sorted(monthly_map.keys())

        slope = calculate_linear_slope(monthly_series(monthly_map))
        status_label = determine_trend_label(slope)

        # Update niche in database
        niche.trend_slope = slope
        niche.status = status_label
        niche.monthly_breakdown = dict(monthly_map)
        db.add(niche)

        monthly_items = [
            MonthlyLaunchCount(month=m, count=monthly_map[m])
            for m in sorted_months
        ]

        niche_trends.append(
            NicheTrend(
                niche=niche.name,
                cluster_id=niche.cluster_id,
                trend_slope=slope,
                status=status_label,
                monthly_counts=monthly_items,
            )
        )

    await db.commit()

    return TrendsResponse(
        status="success",
        total_niches=len(niche_trends),
        niches=niche_trends,
    )
