import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from httpx import AsyncClient

# Setup path and module isolation
analyst_dir = str(Path(__file__).resolve().parent.parent)
tests_dir = str(Path(__file__).resolve().parent)
if sys.path[0] != analyst_dir:
    sys.path.insert(0, analyst_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(analyst_dir):
            del sys.modules[mod]

from conftest import TestingSessionLocal

from src.models import Card, CardChunk, Niche
from src.scheduler import scheduler, start_scheduler, stop_scheduler
from src.trends_engine import monthly_series


# ==============================================================================
# 1. Health and Ready Probes
# ==============================================================================
@pytest.mark.asyncio
async def test_health_and_ready_endpoints(async_client: AsyncClient):
    # GET /health
    health_res = await async_client.get("/health")
    assert health_res.status_code == 200
    health_data = health_res.json()
    assert health_data["status"] == "ok"
    assert health_data["service"] == "analyst"

    # GET /ready
    ready_res = await async_client.get("/ready")
    assert ready_res.status_code == 200
    ready_data = ready_res.json()
    assert ready_data["status"] == "ready"
    assert ready_data["database"] == "connected"
    assert "scheduler" in ready_data


# ==============================================================================
# 2. POST /cluster Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_cluster_empty_database(async_client: AsyncClient):
    res = await async_client.post("/cluster")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "no_cards_found"
    assert data["total_cards"] == 0
    assert data["total_clusters"] == 0


@pytest.mark.asyncio
async def test_cluster_cards_by_niche(async_client: AsyncClient):
    # Seed 6 cards: 3 devtools cards, 3 database cards
    async with TestingSessionLocal() as session:
        cards: list[Card] = []
        for i in range(3):
            cid = uuid.uuid4()
            c = Card(
                id=cid,
                name=f"DevTool-{i}",
                one_liner=f"DevTools product {i}",
                problem="Slow continuous integration feedback.",
                customer="Developers",
                niche_tags=["devtools", "ci-cd"],
                stage="mvp",
                source="hackernews",
                url=f"https://github.com/org/dev-{i}",
                published_at=datetime(2026, 1, 15, tzinfo=UTC),
                fetched_at=datetime.now(UTC),
                text=f"DevTools CI/CD optimization platform {i}",
            )
            # Create a distinct embedding for devtools (higher on first dims)
            emb = [1.0 if j < 100 else 0.0 for j in range(1536)]
            chunk = CardChunk(
                chunk_id=uuid.uuid4(),
                card_id=cid,
                chunk_index=0,
                text=c.text,
                embedding=emb,
                date=datetime.now(UTC),
            )
            cards.append(c)
            session.add_all([c, chunk])

        for i in range(3):
            cid = uuid.uuid4()
            c = Card(
                id=cid,
                name=f"DbTool-{i}",
                one_liner=f"Database guardian {i}",
                problem="Postgres query degradation and indexing issues.",
                customer="DBAs",
                niche_tags=["database", "postgres"],
                stage="growth",
                source="reddit",
                url=f"https://github.com/org/db-{i}",
                published_at=datetime(2026, 2, 10, tzinfo=UTC),
                fetched_at=datetime.now(UTC),
                text=f"Database indexing and slow query analyzer {i}",
            )
            # Create a distinct embedding for database (higher on later dims)
            emb = [1.0 if j >= 500 and j < 600 else 0.0 for j in range(1536)]
            chunk = CardChunk(
                chunk_id=uuid.uuid4(),
                card_id=cid,
                chunk_index=0,
                text=c.text,
                embedding=emb,
                date=datetime.now(UTC),
            )
            cards.append(c)
            session.add_all([c, chunk])

        await session.commit()

    # Trigger POST /cluster
    res = await async_client.post("/cluster")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["total_cards"] == 6
    assert data["total_clusters"] >= 1

    # Verify cluster naming and card association
    cluster_names = [c["name"].lower() for c in data["clusters"]]
    assert any("database" in name or "postgres" in name for name in cluster_names) or any(
        "devtools" in name or "ci-cd" in name for name in cluster_names
    )

    # Verify clusters are stored in niches table
    async with TestingSessionLocal() as session:
        from sqlalchemy import select
        niches = (await session.execute(select(Niche))).scalars().all()
        assert len(niches) == data["total_clusters"]
        for n in niches:
            assert n.card_count > 0
            assert len(n.card_ids) == n.card_count


# ==============================================================================
# 3. POST /trends Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_compute_niche_trends(async_client: AsyncClient):
    card_ids_rising: list[str] = []
    card_ids_saturated: list[str] = []

    async with TestingSessionLocal() as session:
        # 1. Create cards with rising launches: 1 in Jan, 2 in Feb, 4 in Mar
        launch_schedule_rising = [
            (datetime(2026, 1, 10, tzinfo=UTC), 1),
            (datetime(2026, 2, 10, tzinfo=UTC), 2),
            (datetime(2026, 3, 10, tzinfo=UTC), 4),
        ]
        for dt, count in launch_schedule_rising:
            for k in range(count):
                cid = uuid.uuid4()
                card_ids_rising.append(str(cid))
                c = Card(
                    id=cid,
                    name=f"RisingApp-{dt.month}-{k}",
                    one_liner="Rising AI agent tool",
                    problem="AI agents need memory coordination.",
                    customer="Engineers",
                    niche_tags=["ai-agents"],
                    stage="mvp",
                    source="hackernews",
                    url=f"https://example.com/rising-{dt.month}-{k}",
                    published_at=dt,
                    fetched_at=datetime.now(UTC),
                    text="AI agent coordination framework",
                )
                session.add(c)

        # 2. Create cards with saturated/declining launches: 4 in Jan, 2 in Feb, 0 in Mar
        launch_schedule_sat = [
            (datetime(2026, 1, 10, tzinfo=UTC), 4),
            (datetime(2026, 2, 10, tzinfo=UTC), 2),
            (datetime(2026, 3, 10, tzinfo=UTC), 1),
        ]
        for dt, count in launch_schedule_sat:
            for k in range(count):
                cid = uuid.uuid4()
                card_ids_saturated.append(str(cid))
                c = Card(
                    id=cid,
                    name=f"SatApp-{dt.month}-{k}",
                    one_liner="Saturated notes app",
                    problem="Generic note taking app.",
                    customer="Users",
                    niche_tags=["notes"],
                    stage="growth",
                    source="reddit",
                    url=f"https://example.com/sat-{dt.month}-{k}",
                    published_at=dt,
                    fetched_at=datetime.now(UTC),
                    text="Note taking application",
                )
                session.add(c)

        # Seed the corresponding niches
        niche_rising = Niche(
            id=uuid.uuid4(),
            name="AI-Agents",
            cluster_id=0,
            tags=["ai-agents"],
            card_count=len(card_ids_rising),
            card_ids=card_ids_rising,
            trend_slope=0.0,
            status="flat",
        )
        niche_sat = Niche(
            id=uuid.uuid4(),
            name="Notes",
            cluster_id=1,
            tags=["notes"],
            card_count=len(card_ids_saturated),
            card_ids=card_ids_saturated,
            trend_slope=0.0,
            status="flat",
        )
        session.add_all([niche_rising, niche_sat])
        await session.commit()

    # Trigger POST /trends
    res = await async_client.post("/trends")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["total_niches"] == 2

    trends_map = {n["niche"]: n for n in data["niches"]}
    assert "AI-Agents" in trends_map
    assert "Notes" in trends_map

    # AI-Agents: month counts [1, 2, 4] -> positive slope >= 0.5 -> "rising"
    assert trends_map["AI-Agents"]["trend_slope"] > 0
    assert trends_map["AI-Agents"]["status"] == "rising"

    # Notes: month counts [4, 2, 1] -> negative slope <= -0.2 -> "saturated"
    assert trends_map["Notes"]["trend_slope"] < 0
    assert trends_map["Notes"]["status"] == "saturated"


# ==============================================================================
# 4. GET /gaps Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_get_market_gaps(async_client: AsyncClient):
    gap_card_ids: list[str] = []
    active_card_ids: list[str] = []

    async with TestingSessionLocal() as session:
        # 1. Unmet gap niche: cards have high complaint keywords ("slow", "broken", "pain")
        # and low recent launches (trend_slope < 0.1)
        for i in range(2):
            cid = uuid.uuid4()
            gap_card_ids.append(str(cid))
            c = Card(
                id=cid,
                name=f"LegacyDB-{i}",
                one_liner="Legacy DB sync tool",
                problem="Our sync is painfully slow and broken under production loads.",
                customer="DBAs",
                niche_tags=["legacy-db"],
                stage="idea",
                source="hackernews",
                url=f"https://news.ycombinator.com/item?id=legacy-{i}",
                published_at=datetime(2026, 1, 10, tzinfo=UTC),
                fetched_at=datetime.now(UTC),
                text="Developers face massive pain point with broken database sync.",
            )
            session.add(c)

        # 2. Active niche: cards also have complaints, but trend_slope >= 0.1 (active launches)
        for i in range(2):
            cid = uuid.uuid4()
            active_card_ids.append(str(cid))
            c = Card(
                id=cid,
                name=f"FastAPIApp-{i}",
                one_liner="API gateway",
                problem="Slow cold starts on serverless.",
                customer="Developers",
                niche_tags=["serverless"],
                stage="growth",
                source="github",
                url=f"https://github.com/serverless-{i}",
                published_at=datetime(2026, 2, 10, tzinfo=UTC),
                fetched_at=datetime.now(UTC),
                text="Serverless cold start mitigation.",
            )
            session.add(c)

        niche_gap = Niche(
            id=uuid.uuid4(),
            name="Legacy-DB",
            cluster_id=0,
            tags=["legacy-db"],
            card_count=len(gap_card_ids),
            card_ids=gap_card_ids,
            trend_slope=0.02,  # Low recent launches: < 0.1
            status="flat",
        )
        niche_active = Niche(
            id=uuid.uuid4(),
            name="Serverless",
            cluster_id=1,
            tags=["serverless"],
            card_count=len(active_card_ids),
            card_ids=active_card_ids,
            trend_slope=0.75,  # Active recent launches: >= 0.1
            status="rising",
        )
        session.add_all([niche_gap, niche_active])
        await session.commit()

    # Query GET /gaps
    res = await async_client.get("/gaps")
    assert res.status_code == 200
    data = res.json()
    assert data["total_gaps"] >= 1

    gap_names = [g["niche"] for g in data["gaps"]]
    assert "Legacy-DB" in gap_names
    assert "Serverless" not in gap_names  # Excluded because slope >= 0.1

    gap_item = next(g for g in data["gaps"] if g["niche"] == "Legacy-DB")
    assert "pain" in gap_item["gap_description"].lower() or "complaint" in gap_item["gap_description"].lower()
    assert len(gap_item["supporting_card_ids"]) == 2
    for cid in gap_card_ids:
        assert cid in gap_item["supporting_card_ids"]


# ==============================================================================
# 5. Scheduler Lifecycle Test
# ==============================================================================
@pytest.mark.asyncio
async def test_scheduler_lifecycle():
    assert not scheduler.running
    start_scheduler()
    assert scheduler.running
    # Verify job registered
    job = scheduler.get_job("weekly_clustering_job")
    assert job is not None
    stop_scheduler()
    import asyncio
    await asyncio.sleep(0.02)
    assert not scheduler.running


# ==============================================================================
# On-demand analysis
# ==============================================================================
def test_monthly_series_keeps_empty_months_and_the_last_year():
    assert monthly_series({"2026-01": 2, "2026-04": 1}) == [2, 0, 0, 1]
    assert monthly_series({"2019-01": 9, "2026-02": 1}) == [0] * 11 + [1]


@pytest.mark.asyncio
async def test_gaps_clusters_first_when_no_job_has_run(async_client: AsyncClient):
    async with TestingSessionLocal() as session:
        for i in range(3):
            session.add(
                Card(
                    id=uuid.uuid4(),
                    name=f"Report {i}",
                    one_liner="A complaint",
                    problem="The build is slow and broken.",
                    customer="Developers",
                    niche_tags=["devtools"],
                    stage="idea",
                    source="hackernews",
                    url=f"https://example.org/{i}",
                    published_at=datetime(2026, 1, 15, tzinfo=UTC),
                    text="The build is slow and broken.",
                )
            )
        await session.commit()

    res = await async_client.get("/gaps")

    assert res.status_code == 200
    assert res.json()["total_gaps"] >= 1
