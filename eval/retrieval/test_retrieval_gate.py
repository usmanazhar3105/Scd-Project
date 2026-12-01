import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from eval.retrieval.conftest import EvalSessionLocal
from src.embedder import embed_query
from src.models import Card, CardChunk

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
async def test_retrieval_gate_recall_at_5(async_client: AsyncClient):
    """Retrieval Gate: Seed 20 benchmark cards and require Recall@5 >= 0.60."""
    ground_truth_map: dict[str, str] = {}

    async with EvalSessionLocal() as session:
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

    hits = 0
    total_queries = len(BENCHMARK_PAIRS)

    for query, _ in BENCHMARK_PAIRS:
        expected_card_id = ground_truth_map[query]
        res = await async_client.post("/search", json={"query": query, "top_k": 5})
        assert res.status_code == 200
        data = res.json()
        retrieved_ids = [e["card_id"] for e in data["evidence"]]
        if expected_card_id in retrieved_ids:
            hits += 1

    recall_at_5 = hits / total_queries
    print(f"\n[Retrieval Gate] Recall@5: {recall_at_5:.2%} ({hits}/{total_queries} queries hit target card)")

    # The gate fails if Recall@5 < 0.60
    assert recall_at_5 >= 0.60, f"Retrieval gate failed: Recall@5 was {recall_at_5:.2%}, required >= 60.0%"
