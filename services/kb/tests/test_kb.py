import sys
from pathlib import Path

kb_dir = str(Path(__file__).resolve().parent.parent)
tests_dir = str(Path(__file__).resolve().parent)
if sys.path[0] != kb_dir:
    sys.path.insert(0, kb_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(kb_dir):
            del sys.modules[mod]

import uuid
from datetime import UTC, datetime

import pytest
from conftest import TestingSessionLocal
from httpx import AsyncClient

from src.embedder import embed_query
from src.models import Card, CardChunk


# ==============================================================================
# 1. Card Endpoint Tests: GET /cards/{id}
# ==============================================================================
@pytest.mark.asyncio
async def test_get_card_by_id_success(async_client: AsyncClient):
    card_id = uuid.uuid4()
    async with TestingSessionLocal() as session:
        card = Card(
            id=card_id,
            name="QueryShield",
            one_liner="Automated Postgres query anti-pattern guardian",
            problem="Developers write slow unindexed table joins.",
            customer="Postgres DBAs",
            niche_tags=["database", "postgres", "devtools"],
            stage="mvp",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=12345",
            fetched_at=datetime.now(UTC),
            text="QueryShield inspects SQL queries in CI pipelines.",
        )
        session.add(card)
        await session.commit()

    res = await async_client.get(f"/cards/{card_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == str(card_id)
    assert data["name"] == "QueryShield"
    assert data["customer"] == "Postgres DBAs"
    assert "postgres" in data["niche_tags"]


@pytest.mark.asyncio
async def test_get_card_by_id_not_found(async_client: AsyncClient):
    random_id = uuid.uuid4()
    res = await async_client.get(f"/cards/{random_id}")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"]


# ==============================================================================
# 2. Niches & Freshness Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_get_niches_with_trend_slope(async_client: AsyncClient):
    async with TestingSessionLocal() as session:
        c1 = Card(
            id=uuid.uuid4(),
            name="ToolA",
            one_liner="AI agent testing",
            problem="Flaky tests",
            customer="MLOps",
            niche_tags=["ai-agents", "testing"],
            stage="idea",
            source="github",
            url="https://github.com/a/a",
            fetched_at=datetime.now(UTC),
            text="AI agent evaluation harness.",
        )
        c2 = Card(
            id=uuid.uuid4(),
            name="ToolB",
            one_liner="Vector db sync",
            problem="Sync delay",
            customer="Engineers",
            niche_tags=["ai-agents", "database"],
            stage="mvp",
            source="reddit",
            url="https://reddit.com/r/startups/b",
            fetched_at=datetime.now(UTC),
            text="Vector DB synchronization pipeline.",
        )
        session.add_all([c1, c2])
        await session.commit()

    res = await async_client.get("/niches")
    assert res.status_code == 200
    niches = res.json()
    assert len(niches) >= 2
    ai_agent_niche = next((n for n in niches if n["niche"] == "ai-agents"), None)
    assert ai_agent_niche is not None
    assert ai_agent_niche["count"] == 2
    assert "trend_slope" in ai_agent_niche
    assert "growth_percentage" in ai_agent_niche


@pytest.mark.asyncio
async def test_post_freshness_stats(async_client: AsyncClient):
    async with TestingSessionLocal() as session:
        card = Card(
            id=uuid.uuid4(),
            name="FreshTool",
            one_liner="Incident bot",
            problem="Downtime",
            customer="SRE",
            niche_tags=["devtools"],
            stage="growth",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=fresh",
            fetched_at=datetime.now(UTC),
            text="Slack incident postmortem bot.",
        )
        session.add(card)
        await session.commit()

    res = await async_client.post("/freshness")
    assert res.status_code == 200
    data = res.json()
    assert data["total_cards"] >= 1
    assert "hackernews" in data["sources_summary"]
    assert len(data["weekly_coverage"]) >= 1


# ==============================================================================
# 3. Health & Ready Probes
# ==============================================================================
@pytest.mark.asyncio
async def test_health_and_ready_probes(async_client: AsyncClient):
    h_res = await async_client.get("/health")
    assert h_res.status_code == 200
    assert h_res.json() == {"status": "healthy"}

    r_res = await async_client.get("/ready")
    assert r_res.status_code == 200
    assert "status" in r_res.json()
    assert "database" in r_res.json()


# ==============================================================================
# 4. Hybrid Search & Redis Caching
# ==============================================================================
@pytest.mark.asyncio
async def test_search_and_redis_caching(async_client: AsyncClient):
    card_id = uuid.uuid4()
    chunk_id = uuid.uuid4()
    text_content = "Postgres slow query plan analyzer and automated index synthesis."
    vec = embed_query(text_content)

    async with TestingSessionLocal() as session:
        card = Card(
            id=card_id,
            name="PostgresPlanGuard",
            one_liner="Query plan analyzer",
            problem="Slow execution plans in production.",
            customer="DBAs",
            niche_tags=["database", "postgres"],
            stage="mvp",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=998877",
            fetched_at=datetime.now(UTC),
            text=text_content,
        )
        chunk = CardChunk(
            chunk_id=chunk_id,
            card_id=card_id,
            chunk_index=0,
            text=text_content,
            embedding=vec,
            date=datetime.now(UTC),
        )
        session.add_all([card, chunk])
        await session.commit()

    query_payload = {
        "query": "Postgres slow query plan analyzer",
        "top_k": 5,
    }

    # 1st call: Computed
    res1 = await async_client.post("/search", json=query_payload)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["cached"] is False
    assert len(data1["evidence"]) >= 1
    assert data1["evidence"][0]["card_id"] == str(card_id)

    # 2nd call: Returned from Cache (TTL 1 hour)
    res2 = await async_client.post("/search", json=query_payload)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["cached"] is True
    assert len(data2["evidence"]) == len(data1["evidence"])


# ==============================================================================
# 5. Retrieval Quality Benchmark on 20 Hand-Written Queries (Recall@5 >= 0.60)
# ==============================================================================
BENCHMARK_PAIRS = [
    ("PostgreSQL query indexing anti-pattern detector", "Automated PostgreSQL index optimizer and unindexed join scanner."),
    ("Synthetic benchmark test harness for AI agents", "Evaluation framework creating synthetic environments to test agentic tool calls."),
    ("Slack bot for automated postmortem generation", "Integrates with PagerDuty and Slack to synthesize incident postmortem timelines."),
    ("Kubernetes cloud cost runaway prevention", "Real-time FinOps agent that flags runaway cloud GPU cluster costs and orphan nodes."),
    ("eBPF network packet security monitor for microservices", "Non-intrusive eBPF kernel agent observing HTTP payload anomalies in Kubernetes."),
    ("Next.js server-side rendering caching proxy", "Edge reverse proxy caching dynamic SSR routes and invalidating on webhook events."),
    ("Database schema migration rollback tester in CI", "Ephemeral Postgres branch runner verifying zero-downtime schema migrations."),
    ("Automated pull request code reviewer with security checks", "GitHub Action using static analysis and LLM to review security vulnerabilities."),
    ("Redis memory leak and key expiration debugger", "Real-time Redis memory profiler identifying unevicted keys and prefix usage."),
    ("OpenTelemetry distributed tracing span visualizer", "Lightweight self-hosted trace collector visualizing distributed span latency."),
    ("B2B SaaS churn prediction and customer health score", "ML pipeline computing daily customer health scores from product usage telemetries."),
    ("TypeScript API contract validator for OpenAPI specs", "CLI tool validating backend endpoints against OpenAPI schema specifications."),
    ("Kafka topic consumer lag alerting and autoscaler", "KEDA metrics adapter scaling Kafka consumers based on partition lag trends."),
    ("Automated SOC2 compliance evidence collector", "Automated audit trail generator extracting access logs from AWS and GitHub."),
    ("LLM prompt regression testing and hallucination guard", "Continuous integration suite benchmarking prompt changes against golden test sets."),
    ("Mobile React Native bundle size visualizer", "Visual treemap analyzer flagging oversized dependencies in React Native bundles."),
    ("Microservices gRPC mock server and proto stub generator", "Zero-setup mock gRPC server generating realistic response payloads from proto files."),
    ("WebAssembly edge sandbox for user-defined plugins", "High-performance Wasm sandbox enabling multi-tenant script execution safely."),
    ("Docker image vulnerability scanner with CVE severity", "Fast container image scanner reporting CVE severity and base image patches."),
    ("FastAPI rate limiter with Redis token bucket", "High-throughput token bucket rate limiter middleware for FastAPI backends."),
]


@pytest.mark.asyncio
async def test_retrieval_quality_20_queries_recall_at_5(async_client: AsyncClient):
    ground_truth_map: dict[str, str] = {}

    # Seed 20 test cards with chunks into database
    async with TestingSessionLocal() as session:
        for idx, (query, content) in enumerate(BENCHMARK_PAIRS, 1):
            card_id = uuid.uuid4()
            chunk_id = uuid.uuid4()
            ground_truth_map[query] = str(card_id)

            vec = embed_query(content)
            card = Card(
                id=card_id,
                name=f"VentureBench-{idx}",
                one_liner=content[:200],
                problem=f"Pain point addressed by VentureBench-{idx}: {content}",
                customer="Engineers",
                niche_tags=["devtools", "benchmark"],
                stage="mvp",
                source="hackernews" if idx % 2 == 0 else "github",
                url=f"https://github.com/benchmarks/repo-{idx}",
                fetched_at=datetime.now(UTC),
                text=content,
            )
            chunk = CardChunk(
                chunk_id=chunk_id,
                card_id=card_id,
                chunk_index=0,
                text=content,
                embedding=vec,
                date=datetime.now(UTC),
            )
            session.add_all([card, chunk])

        await session.commit()

    # Evaluate Recall@5 across all 20 queries
    hits = 0
    total_queries = len(BENCHMARK_PAIRS)

    for query, _ in BENCHMARK_PAIRS:
        expected_card_id = ground_truth_map[query]
        res = await async_client.post(
            "/search",
            json={"query": query, "top_k": 5},
        )
        assert res.status_code == 200
        data = res.json()
        retrieved_ids = [e["card_id"] for e in data["evidence"]]

        if expected_card_id in retrieved_ids:
            hits += 1

    recall_at_5 = hits / total_queries
    print("\n==========================================")
    print(f"Retrieval Benchmark: {hits}/{total_queries} queries retrieved target card.")
    print(f"Recall@5: {recall_at_5:.2%} (Requirement: >= 60.00%)")
    print("==========================================")

    assert recall_at_5 >= 0.60, f"Recall@5 was {recall_at_5:.2%}, expected at least 60.0%"


# ==============================================================================
# 6. On-demand ingestion and evidence ids
# ==============================================================================
@pytest.mark.asyncio
async def test_ingest_is_repeatable_and_ids_are_stable(async_client: AsyncClient):
    items = [
        {
            "source": "github",
            "url": "https://github.com/example/zebra-linter",
            "title": "Zebra linter",
            "raw_text": "<p>Zebra migration linter finds <script>x()</script> unsafe schema changes.</p>",
        }
    ]
    first = (await async_client.post("/ingest", json={"items": items})).json()
    second = (await async_client.post("/ingest", json={"items": items})).json()
    assert first == {"added": 1, "skipped": 0}
    assert second == {"added": 0, "skipped": 1}

    found = (await async_client.post("/search", json={"query": "zebra migration linter", "top_k": 1})).json()
    item = found["evidence"][0]
    assert item["evidence_id"] == f"{item['card_id']}#c0"
    assert item["title"] == "Zebra linter"
    assert "x()" not in item["quote"]


@pytest.mark.asyncio
async def test_ingest_rejects_a_url_that_is_not_http(async_client: AsyncClient):
    bad = [{"source": "x", "url": "file:///etc/passwd", "title": "t"}]
    assert (await async_client.post("/ingest", json={"items": bad})).status_code == 422


def test_postgres_search_uses_vector_and_full_text():
    from sqlalchemy.dialects import postgresql

    from src.schemas import SearchFilters
    from src.search_engine import postgres_search_statement

    statement = postgres_search_statement("slow joins", embed_query("slow joins"), SearchFilters(niche="database"))
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "<=>" in sql and "ts_rank_cd" in sql and "to_tsquery" in sql and "LIMIT" in sql
