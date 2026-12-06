import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from src.redis_client import _in_memory_queue, redis_manager
from src.scouts.github import GitHubScout
from src.scouts.hackernews import HackerNewsScout
from src.scouts.reddit import RedditScout


# ==============================================================================
# 1. HackerNews Scout Unit Test
# ==============================================================================
@pytest.mark.asyncio
async def test_hackernews_scout_extraction():
    scout = HackerNewsScout()

    def mock_fetch_side_effect(url: str):
        if "showstories.json" in url:
            return {
                "url": url,
                "content": json.dumps([101, 102]),
                "fetched_at": "2026-11-27T10:00:00Z",
            }
        if "askstories.json" in url:
            return {
                "url": url,
                "content": json.dumps([201]),
                "fetched_at": "2026-11-27T10:00:00Z",
            }
        if "item/101.json" in url:
            item_data = {
                "id": 101,
                "type": "story",
                "title": "Show HN: IdeaValidator – Autonomous Venture Screening",
                "by": "founder_bob",
                "score": 158,
                "descendants": 42,
                "time": 1700000000,
                "text": "We built a multi-agent system to evaluate product demand.",
                "url": "https://ideavalidator.io",
            }
            return {
                "url": url,
                "content": json.dumps(item_data),
                "fetched_at": "2026-11-27T10:01:00Z",
            }
        return {"url": url, "content": "{}", "fetched_at": "2026-11-27T10:02:00Z"}

    with patch(
        "src.scouts.hackernews.call_m5_fetch", new_callable=AsyncMock
    ) as mock_fetch:
        mock_fetch.side_effect = mock_fetch_side_effect
        items = await scout.run(limit=2)

        assert len(items) >= 1
        item = items[0]
        # Validate required shape: { source, url, title, raw_text, published_at, fetched_at }
        assert item.source == "hackernews"
        assert item.url == "https://ideavalidator.io"
        assert "Show HN: IdeaValidator" in item.title
        assert "Score: 158" in item.raw_text
        assert "Comments: 42" in item.raw_text
        assert item.published_at is not None
        assert item.fetched_at is not None


# ==============================================================================
# 2. GitHub Scout Unit Test
# ==============================================================================
@pytest.mark.asyncio
async def test_github_scout_extraction():
    scout = GitHubScout()

    mock_github_response = {
        "items": [
            {
                "full_name": "astral-sh/uv",
                "html_url": "https://github.com/astral-sh/uv",
                "description": "An extremely fast Python package and project manager written in Rust.",
                "stargazers_count": 42500,
                "language": "Rust",
                "topics": ["python", "package-manager", "cli"],
                "forks_count": 1200,
                "created_at": "2024-02-15T12:00:00Z",
            }
        ]
    }

    with patch("src.scouts.github.call_m5_fetch", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = {
            "url": "https://api.github.com/search/repositories",
            "content": json.dumps(mock_github_response),
            "fetched_at": "2026-11-27T11:00:00Z",
        }

        items = await scout.run(limit=1)
        assert len(items) == 1
        item = items[0]

        # Validate required shape
        assert item.source == "github"
        assert item.url == "https://github.com/astral-sh/uv"
        assert item.title == "astral-sh/uv"
        assert "An extremely fast Python package" in item.raw_text
        assert "Stars: 42500" in item.raw_text
        assert "Language: Rust" in item.raw_text
        assert "Topics: python, package-manager, cli" in item.raw_text
        assert item.published_at == "2024-02-15T12:00:00Z"
        assert item.fetched_at == "2026-11-27T11:00:00Z"


# ==============================================================================
# 3. Reddit Scout Unit Test
# ==============================================================================
@pytest.mark.asyncio
async def test_reddit_scout_extraction():
    scout = RedditScout()

    mock_reddit_response = {
        "data": {
            "children": [
                {
                    "data": {
                        "title": "How I validated my micro-SaaS to $5k MRR before writing code",
                        "selftext": "I interviewed 30 engineers experiencing database query slowdowns...",
                        "permalink": "/r/startups/comments/123/micro_saas_validation/",
                        "ups": 389,
                        "num_comments": 87,
                        "subreddit": "startups",
                        "author": "dev_founder",
                        "created_utc": 1710000000,
                    }
                }
            ]
        }
    }

    with patch("src.scouts.reddit.call_m5_fetch", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = {
            "url": "https://www.reddit.com/r/startups/hot.json",
            "content": json.dumps(mock_reddit_response),
            "fetched_at": "2026-11-27T11:15:00Z",
        }

        items = await scout.run(limit=1)
        assert len(items) >= 1
        item = items[0]

        # Validate required shape
        assert item.source == "reddit"
        assert (
            item.url
            == "https://reddit.com/r/startups/comments/123/micro_saas_validation/"
        )
        assert "validated my micro-SaaS" in item.title
        assert "I interviewed 30 engineers" in item.raw_text
        assert "Upvotes: 389" in item.raw_text
        assert "Subreddit: r/startups" in item.raw_text
        assert item.published_at is not None
        assert item.fetched_at == "2026-11-27T11:15:00Z"


# ==============================================================================
# 4. POST /fetch Trigger Endpoint & Redis Enqueueing
# ==============================================================================
@pytest.mark.asyncio
async def test_trigger_scout_fetch_synchronous(async_client: AsyncClient):
    # Clear in-memory queue before test
    _in_memory_queue.clear()

    mock_hn_items = {
        "items": [
            {
                "full_name": "example/repo",
                "html_url": "https://github.com/example/repo",
                "description": "Test Repo",
                "stargazers_count": 99,
                "language": "Python",
                "topics": ["ai"],
                "created_at": "2026-01-01T00:00:00Z",
            }
        ]
    }

    with patch("src.scouts.github.call_m5_fetch", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = {
            "url": "https://api.github.com/search/repositories",
            "content": json.dumps(mock_hn_items),
            "fetched_at": "2026-11-27T12:00:00Z",
        }

        response = await async_client.post(
            "/fetch",
            json={"scout": "github", "limit": 1, "background": False},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert data["scout"] == "github"
        assert data["queue_key"] == "raw_items"
        assert data["items_count"] == 1
        assert len(data["items"]) == 1

        # Check that item was stored into Redis queue key 'raw_items'
        queue_len = await redis_manager.get_queue_length()
        assert queue_len >= 1


@pytest.mark.asyncio
async def test_trigger_scout_fetch_background(async_client: AsyncClient):
    response = await async_client.post(
        "/fetch",
        json={"scout": "hackernews", "limit": 5, "background": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "triggered_in_background"
    assert data["scout"] == "hackernews"


@pytest.mark.asyncio
async def test_trigger_scout_invalid_name(async_client: AsyncClient):
    response = await async_client.post(
        "/fetch",
        json={"scout": "invalid_platform_name"},
    )
    assert response.status_code == 422


# ==============================================================================
# 5. Probes: /health & /ready
# ==============================================================================
@pytest.mark.asyncio
async def test_health_probe(async_client: AsyncClient):
    response = await async_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


@pytest.mark.asyncio
async def test_ready_probe(async_client: AsyncClient):
    response = await async_client.get("/ready")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "redis" in data
    assert "tools_service" in data


@pytest.mark.asyncio
async def test_query_reaches_the_search_apis():
    hits = {"hits": [{"objectID": "9", "title": "Slow joins", "points": 3, "num_comments": 1}]}
    with patch("src.scouts.hackernews.call_m5_fetch", new_callable=AsyncMock) as hn:
        hn.return_value = {"content": json.dumps(hits), "fetched_at": "2026-11-27T10:00:00Z"}
        items = await HackerNewsScout().run(limit=5, query="slow joins")
    assert "hn.algolia.com" in hn.await_args.args[0] and "query=slow+joins" in hn.await_args.args[0]
    assert items[0].url == "https://news.ycombinator.com/item?id=9"

    with patch("src.scouts.github.call_m5_fetch", new_callable=AsyncMock) as gh:
        gh.return_value = {"content": "{}", "fetched_at": "x"}
        await GitHubScout().run(limit=1, query="slow joins")
    assert "q=slow+joins" in gh.await_args.args[0]
