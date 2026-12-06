"""Drift report from the stored cards and verdicts. A missing table gives empty numbers."""

import json
import logging
from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas import DriftResponse

logger = logging.getLogger("agentops_drift")


async def _rows(db: AsyncSession, query: str) -> list:
    try:
        return list((await db.execute(text(query))).all())
    except Exception as exc:
        await db.rollback()
        logger.warning("Drift query failed: %s", exc)
        return []


def _when(value) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _tags(value) -> list[str]:
    return json.loads(value) if isinstance(value, str) else (value or [])


def _shares(verdicts: list[str]) -> dict[str, float]:
    total = len(verdicts)
    counts = Counter(verdicts)
    return {name: round(100 * n / total, 1) for name, n in counts.items()} if total else {}


async def compute_drift(db: AsyncSession, weeks_back: int = 1) -> DriftResponse:
    """Compare the last period with the period of the same length before it."""
    now = datetime.now(UTC)
    span = timedelta(days=7 * weeks_back)
    start, before = now - span, now - 2 * span

    cards = [
        (source, _when(fetched), _tags(tags))
        for source, fetched, tags in await _rows(db, "SELECT source, fetched_at, niche_tags FROM cards")
    ]
    new = Counter(source for source, at, _ in cards if at >= start)
    old = Counter(source for source, at, _ in cards if before <= at < start)

    new_tags = {t for _, at, tags in cards if at >= start for t in tags}
    earlier_tags = {t for _, at, tags in cards if at < start for t in tags}
    newest = max((at for _, at, _ in cards), default=None)

    verdicts = [
        (str(verdict), _when(at))
        for verdict, at in await _rows(db, "SELECT verdict, created_at FROM verdicts")
    ]
    current = _shares([v for v, at in verdicts if at >= start])
    previous = _shares([v for v, at in verdicts if before <= at < start])
    # Total variation distance in percentage points. It needs both periods.
    shift = (
        round(sum(abs(current.get(k, 0) - previous.get(k, 0)) for k in current | previous) / 2, 1)
        if current and previous
        else None
    )

    return DriftResponse(
        period_start=start.isoformat(),
        period_end=now.isoformat(),
        data_freshness={
            "total_cards": len(cards),
            "newest_card_at": newest.isoformat() if newest else None,
            "age_hours": round((now - newest).total_seconds() / 3600, 1) if newest else None,
        },
        cards_added_this_week=dict(new),
        cards_added_last_week=dict(old),
        source_growth_rate={s: round((new[s] - old[s]) / old[s], 4) for s in old},
        niche_coverage_change={
            "niches_this_period": len(new_tags),
            "new_niches_detected": sorted(new_tags - earlier_tags),
        },
        verdict_distribution_shift={
            "this_period_pct": current,
            "last_period_pct": previous,
            "shift_points": shift,
        },
    )
