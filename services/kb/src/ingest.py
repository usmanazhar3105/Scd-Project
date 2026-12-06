"""Cards for items fetched on demand. The ingestion job does the bulk load."""

import html
import re
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.embedder import embed_query
from src.models import Card, CardChunk
from src.schemas import IngestItem, IngestResponse

MAX_TEXT_LENGTH = 2000
CHUNK_WORDS = 220
NICHES = ("devtools", "database", "ai-agents", "postgres", "observability", "saas", "fintech", "infrastructure")


def _clean(text: str) -> str:
    without_tags = re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", html.unescape(text), flags=re.I | re.S)
    return " ".join(without_tags.split())[:MAX_TEXT_LENGTH]


async def ingest_items(db: AsyncSession, items: list[IngestItem]) -> IngestResponse:
    urls = [item.url for item in items]
    known = set((await db.execute(select(Card.url).where(Card.url.in_(urls)))).scalars())
    added = 0
    for item in items:
        if item.url in known:
            continue
        known.add(item.url)
        title = _clean(item.title)[:255]
        body = _clean(item.raw_text) or title
        words = body.split()
        card = Card(
            name=title,
            one_liner=body.split(". ")[0][:500],
            problem=body[:500],
            customer="Not stated",
            niche_tags=[n for n in NICHES if n in body.lower()] or [item.source],
            source=item.source,
            url=item.url,
            published_at=item.published_at,
            fetched_at=datetime.now(UTC),
            text=body,
        )
        card.chunks = [
            CardChunk(chunk_index=index, text=chunk, embedding=embed_query(chunk))
            for index, chunk in enumerate(
                " ".join(words[start : start + CHUNK_WORDS]) for start in range(0, len(words), CHUNK_WORDS)
            )
        ]
        db.add(card)
        added += 1
    await db.commit()
    return IngestResponse(added=added, skipped=len(items) - added)
