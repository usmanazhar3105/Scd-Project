import uuid

from sqlalchemy import select

from src.chunker import chunk_text
from src.cleaner import clean_raw_text, normalize_whitespace, strip_html, truncate_text
from src.embedder import embed_single_text, embed_texts
from src.models import Card, CardChunk
from src.pipeline import process_raw_item, run_ingestion_batch
from src.seed_data import generate_seed_raw_items
from src.sources import collect


# ==============================================================================
# 1. Cleaning Tests
# ==============================================================================
def test_strip_html():
    raw_html = "<p>Welcome to <b>IdeaValidator</b>!</p><script>alert('xss')</script><a href='https://test.io'>Link</a>"
    cleaned = strip_html(raw_html)
    assert "<p>" not in cleaned
    assert "<b>" not in cleaned
    assert "</a>" not in cleaned
    assert "Welcome to IdeaValidator" in cleaned


def test_normalize_whitespace():
    messy = "Line 1   with    tabs.\n\n\n\n\nLine 2     spaced."
    normalized = normalize_whitespace(messy)
    assert "   " not in normalized
    assert "\n\n\n" not in normalized
    assert "Line 1 with tabs." in normalized
    assert "Line 2 spaced." in normalized


def test_truncate_text():
    long_text = "word " * 600  # 3000 chars
    truncated = truncate_text(long_text, max_chars=2000)
    assert len(truncated) <= 2003
    assert truncated.endswith("...")


def test_full_clean_pipeline():
    raw = (
        "<div><h1>Show HN: PostgreSQL Guardian</h1>\n\n<p>Struggling with unindexed joins?</p></div>"
        + (" extra text" * 300)
    )
    cleaned = clean_raw_text(raw, max_chars=2000)
    assert len(cleaned) <= 2003
    assert "<h1" not in cleaned
    assert "<div" not in cleaned
    assert "Show HN: PostgreSQL Guardian" in cleaned


# ==============================================================================
# 2. Chunking Tests
# ==============================================================================
def test_chunking_token_limit_and_card_id():
    card_id = uuid.uuid4()
    # Paragraphs of text
    content = (
        "PostgreSQL query optimizer evaluation and automated index synthesis for high-throughput transactional databases. "
        * 30
    )
    chunks = chunk_text(card_id, content, target_tokens=100, overlap_tokens=10)

    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk["card_id"] == card_id
        assert "chunk_id" in chunk
        assert "chunk_index" in chunk
        assert len(chunk["text"]) > 0


# ==============================================================================
# 3. Embedding Tests
# ==============================================================================
def test_embedding_dimensions_and_normalization():
    text_sample = (
        "Automated postmortem synthesizer for site reliability engineering teams."
    )
    vec = embed_single_text(text_sample)
    assert len(vec) == 1536
    # Verify deterministic unit length (sum of squares ≈ 1.0)
    mag_sq = sum(x * x for x in vec)
    assert 0.98 <= mag_sq <= 1.02


def test_batch_embedding():
    texts = ["First document text", "Second document text", "Third document text"]
    vecs = embed_texts(texts)
    assert len(vecs) == 3
    assert all(len(v) == 1536 for v in vecs)


# ==============================================================================
# 4. Pipeline Deduplication & Idempotency Tests
# ==============================================================================
def test_pipeline_deduplication_and_card_shape(test_session):
    raw_item = {
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=999901",
        "title": "Show HN: QueryGuard – Automated Postgres Index Guardian",
        "raw_text": "Engineering teams waste 20 hours resolving unindexed joins. QueryGuard automates this in CI.",
        "published_at": "2026-11-27T10:00:00Z",
        "fetched_at": "2026-11-27T11:00:00Z",
    }

    # 1st run: Added
    added1, msg1 = process_raw_item(test_session, raw_item)
    assert added1 is True
    assert "Card created" in msg1

    # Verify Card table shape
    card = test_session.execute(
        select(Card).where(Card.url == raw_item["url"])
    ).scalar_one()
    assert card.name == "QueryGuard"
    assert card.source == "hackernews"
    assert card.url == raw_item["url"]
    assert card.one_liner is not None
    assert card.problem is not None
    assert card.customer is not None
    assert isinstance(card.niche_tags, list)
    assert card.stage in ("idea", "mvp", "validation")
    assert card.text is not None

    # Verify CardChunk vector indexing
    chunks = (
        test_session.execute(select(CardChunk).where(CardChunk.card_id == card.id))
        .scalars()
        .all()
    )
    assert len(chunks) >= 1
    assert chunks[0].card_id == card.id
    assert chunks[0].embedding is not None

    # 2nd run: Deduplicated / Skipped (Idempotent)
    added2, msg2 = process_raw_item(test_session, raw_item)
    assert added2 is False
    assert "already indexed" in msg2

    # Total card count in DB must remain 1
    total_cards = test_session.execute(select(Card)).scalars().all()
    assert len(total_cards) == 1


# ==============================================================================
# 5. Seed Generation Test (Target 1500 Across 3 Sources)
# ==============================================================================
def test_generate_1500_seed_items():
    items = generate_seed_raw_items(count=1500)
    assert len(items) == 1500

    sources = {item["source"] for item in items}
    assert "hackernews" in sources
    assert "github" in sources
    assert "reddit" in sources

    # Check required fields on sample items
    for item in items[:10]:
        assert "source" in item
        assert "url" in item
        assert "title" in item
        assert "raw_text" in item
        assert "published_at" in item
        assert "fetched_at" in item


def test_batch_ingestion_run(test_session):
    items = generate_seed_raw_items(count=20)
    stats = run_ingestion_batch(items, session=test_session)

    assert stats["total_evaluated"] == 20
    assert stats["cards_added"] == 20
    assert stats["cards_skipped"] == 0

    # Re-running same batch should skip all 20 (idempotent)
    stats2 = run_ingestion_batch(items, session=test_session)
    assert stats2["cards_added"] == 0
    assert stats2["cards_skipped"] == 20


# ==============================================================================
# 6. Real sources (recorded response shapes, no network)
# ==============================================================================
def test_collect_reads_each_api_and_skips_a_failing_one():
    def fake_fetch(url):
        if "algolia" in url:
            return '{"hits": [{"objectID": "7", "title": "Ask HN: slow builds?", "story_text": "Builds take an hour.", "created_at": "2026-01-02T03:04:05Z"}]}'
        if "github" in url:
            raise RuntimeError("rate limited")
        if "stackexchange" in url:
            return '{"items": [{"link": "https://softwarerecs.stackexchange.com/q/1", "title": "A &amp; B", "body": "<p>Need a tool</p>", "creation_date": 1700000000}]}'
        return '[{"url": "https://dev.to/a/b", "title": "T", "description": "D", "published_at": "2026-01-01T00:00:00Z"}]'

    items = collect(fake_fetch)

    # The same URL on several pages counts once.
    assert sorted(i["source"] for i in items) == ["devto", "hackernews", "stackexchange"]
    assert [i["title"] for i in items if i["source"] == "stackexchange"] == ["A & B"]
