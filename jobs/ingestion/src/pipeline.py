import json
import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import redis
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from src.chunker import chunk_text
from src.cleaner import clean_raw_text
from src.config import settings
from src.database import SessionLocal
from src.embedder import embed_texts
from src.models import Card, CardChunk

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("ingestion_pipeline")


def extract_card_metadata(source: str, title: str, text_content: str) -> dict[str, Any]:
    """Extract and synthesize cards fields from raw item."""
    # Synthesize clean name
    name = title.split("–")[0].split(" - ")[0].replace("Show HN:", "").strip()
    if len(name) > 100:
        name = name[:97] + "..."

    # Synthesize one_liner & problem
    first_sentence = text_content.split(".")[0].strip()
    one_liner = (
        first_sentence if len(first_sentence) < 400 else first_sentence[:397] + "..."
    )
    if not one_liner:
        one_liner = title[:400]

    problem = text_content[:500].strip() or "Unspecified pain point."

    # Identify customer persona
    personas = [
        "DevOps Engineers",
        "Postgres DBAs",
        "B2B SaaS Founders",
        "Platform Engineers",
        "Developers",
    ]
    customer = "Software Engineering Teams"
    for p in personas:
        if p.lower() in text_content.lower():
            customer = p
            break

    # Extract niche tags
    niche_candidates = [
        "devtools",
        "database",
        "ai-agents",
        "postgres",
        "observability",
        "saas",
        "fintech",
        "infrastructure",
    ]
    niche_tags = [tag for tag in niche_candidates if tag in text_content.lower()]
    if not niche_tags:
        niche_tags = ["startup", source]

    return {
        "name": name,
        "one_liner": one_liner,
        "problem": problem,
        "customer": customer,
        "niche_tags": niche_tags,
        "stage": "validation" if "feedback" in text_content.lower() else "mvp",
    }


def process_raw_item(session: Session, raw_item: dict[str, Any]) -> tuple[bool, str]:
    """
    Process a single raw item through the 6-stage pipeline:
    1. Deduplication (check if URL exists in cards table)
    2. Cleaning (strip HTML, normalize whitespace, truncate to 2000 chars)
    3. Card creation (insert into cards table)
    4. Chunking (split into 300-token chunks)
    5. Embedding (call text-embedding-3-small)
    6. Vector storage (insert into card_chunks with vector embedding)

    Returns:
        tuple[bool, str]: (added_flag, message)
    """
    url = raw_item.get("url", "").strip()
    if not url:
        return False, "Missing URL"

    # Stage 1: Deduplication
    exists = session.execute(
        select(Card.id).where(Card.url == url)
    ).scalar_one_or_none()
    if exists:
        return False, f"URL already indexed: {url}"

    # Stage 2: Cleaning
    raw_text = raw_item.get("raw_text", "")
    clean_text = clean_raw_text(raw_text, max_chars=settings.MAX_TEXT_LENGTH)
    if not clean_text:
        clean_text = clean_raw_text(
            raw_item.get("title", ""), max_chars=settings.MAX_TEXT_LENGTH
        )

    # Stage 3: Card Creation
    meta = extract_card_metadata(
        raw_item.get("source", "unknown"), raw_item.get("title", ""), clean_text
    )
    card_id = uuid.uuid4()

    pub_at = None
    if raw_item.get("published_at"):
        try:
            pub_at = datetime.fromisoformat(raw_item["published_at"])
        except Exception:
            pub_at = None

    card = Card(
        id=card_id,
        name=meta["name"],
        one_liner=meta["one_liner"],
        problem=meta["problem"],
        customer=meta["customer"],
        niche_tags=meta["niche_tags"],
        stage=meta["stage"],
        source=raw_item.get("source", "unknown"),
        url=url,
        published_at=pub_at,
        fetched_at=datetime.now(UTC),
        text=clean_text,
    )
    session.add(card)

    # Stage 4: Chunking (300-token chunks)
    chunks_meta = chunk_text(
        card_id, clean_text, target_tokens=settings.CHUNK_TOKEN_SIZE
    )
    if not chunks_meta:
        # Guarantee at least 1 chunk per card
        chunks_meta = [
            {
                "chunk_id": uuid.uuid4(),
                "card_id": card_id,
                "chunk_index": 0,
                "text": clean_text,
            }
        ]

    # Stage 5: Embedding (1536 dims)
    texts_to_embed = [c["text"] for c in chunks_meta]
    vectors = embed_texts(texts_to_embed)

    # Stage 6: Vector Indexing in card_chunks
    now_utc = datetime.now(UTC)
    for c_meta, vec in zip(chunks_meta, vectors, strict=False):
        chunk_obj = CardChunk(
            chunk_id=c_meta["chunk_id"],
            card_id=card_id,
            chunk_index=c_meta["chunk_index"],
            text=c_meta["text"],
            embedding=vec,
            date=now_utc,
        )
        session.add(chunk_obj)

    session.commit()
    return True, f"Card created: {card.name}"


def run_ingestion_batch(
    items: list[dict[str, Any]], session: Session | None = None
) -> dict[str, Any]:
    """
    Execute batch ingestion of raw items, tracking additions, skips, and traces.
    """
    start_time = time.time()
    added_count = 0
    skipped_count = 0
    own_session = False

    if session is None:
        session = SessionLocal()
        own_session = True

    try:
        for idx, item in enumerate(items, 1):
            try:
                added, _ = process_raw_item(session, item)
                if added:
                    added_count += 1
                else:
                    skipped_count += 1
            except Exception as e:
                session.rollback()
                skipped_count += 1
                logger.warning(f"Error processing item #{idx}: {e}")

        elapsed = round(time.time() - start_time, 2)
        cost_est = round(added_count * 0.00004, 5)  # $0.02 per 1M tokens approximation

        # Log trace summary to traces_index if table exists
        try:
            trace_id = f"trace_ingest_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            session.execute(
                text(
                    "INSERT INTO traces_index (run_id, cost, latency, status) "
                    "VALUES (:run_id, :cost, :latency, :status) "
                    "ON CONFLICT (run_id) DO NOTHING;"
                ),
                {
                    "run_id": trace_id,
                    "cost": cost_est,
                    "latency": elapsed,
                    "status": "completed",
                },
            )
            session.commit()
        except Exception:
            session.rollback()

        stats = {
            "total_evaluated": len(items),
            "cards_added": added_count,
            "cards_skipped": skipped_count,
            "duration_seconds": elapsed,
            "estimated_cost_usd": cost_est,
        }
        logger.info(f"Ingestion run completed: {stats}")
        return stats
    finally:
        if own_session:
            session.close()


def drain_redis_queue(max_items: int = 1500) -> list[dict[str, Any]]:
    """Pop raw items from Redis queue 'raw_items'."""
    items: list[dict[str, Any]] = []
    try:
        r = redis.from_url(
            settings.REDIS_URL, decode_responses=True, socket_connect_timeout=2.0
        )
        r.ping()
        while len(items) < max_items:
            raw = r.lpop(settings.REDIS_QUEUE_KEY)
            if not raw:
                break
            try:
                items.append(json.loads(raw))
            except Exception:
                continue
    except Exception as exc:
        logger.warning(f"Could not connect to Redis at {settings.REDIS_URL}: {exc}")

    return items
