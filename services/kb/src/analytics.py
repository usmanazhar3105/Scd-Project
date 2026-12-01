from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Card
from src.schemas import FreshnessResponse, NicheTrendItem, SourceWeeklyCoverage


async def get_niches_trends(db: AsyncSession) -> list[NicheTrendItem]:
    """
    Calculate niche frequency, growth rate, and trend slope.
    Trend slope represents the weekly momentum of incoming cards in each niche.
    """
    result = await db.execute(select(Card))
    cards = result.scalars().all()

    now = datetime.now(UTC)
    recent_cutoff = now - timedelta(days=14)

    total_counts: dict[str, int] = defaultdict(int)
    recent_counts: dict[str, int] = defaultdict(int)

    for card in cards:
        tags = card.niche_tags or []
        card_date = card.fetched_at or now
        if card_date.tzinfo is None:
            card_date = card_date.replace(tzinfo=UTC)
        is_recent = card_date >= recent_cutoff

        for tag in tags:
            tag_clean = tag.strip().lower()
            if not tag_clean:
                continue
            total_counts[tag_clean] += 1
            if is_recent:
                recent_counts[tag_clean] += 1

    trends: list[NicheTrendItem] = []
    for niche, total in total_counts.items():
        recent = recent_counts[niche]
        older = max(1, total - recent)

        # Trend slope calculation: momentum delta normalized by history
        growth_ratio = (recent - older) / older
        growth_pct = round(growth_ratio * 100, 1)
        slope = round(recent / 2.0 - older / 4.0, 3)

        trends.append(
            NicheTrendItem(
                niche=niche,
                count=total,
                trend_slope=slope,
                growth_percentage=growth_pct,
            )
        )

    # Sort by count descending
    trends.sort(key=lambda x: x.count, reverse=True)
    return trends


async def get_freshness_stats(db: AsyncSession) -> FreshnessResponse:
    """
    Return coverage stats per source per week and overall freshness summary.
    """
    result = await db.execute(select(Card))
    cards = result.scalars().all()

    total_cards = len(cards)
    latest_fetch: datetime | None = None
    sources_summary: dict[str, int] = defaultdict(int)
    weekly_breakdown: dict[tuple[str, str], int] = defaultdict(int)

    for card in cards:
        sources_summary[card.source] += 1
        fetched = card.fetched_at
        if fetched:
            if fetched.tzinfo is None:
                fetched = fetched.replace(tzinfo=UTC)
            if latest_fetch is None or fetched > latest_fetch:
                latest_fetch = fetched
            # Group by ISO year-week: e.g. "2026-W48"
            week_str = fetched.strftime("%Y-W%W")
            weekly_breakdown[(card.source, week_str)] += 1

    weekly_coverage = [
        SourceWeeklyCoverage(source=source, week=week, count=count)
        for (source, week), count in sorted(weekly_breakdown.items(), key=lambda x: x[0][1], reverse=True)
    ]

    return FreshnessResponse(
        total_cards=total_cards,
        latest_fetch=latest_fetch,
        weekly_coverage=weekly_coverage,
        sources_summary=dict(sources_summary),
    )
