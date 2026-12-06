"""Real items from official public APIs. Every request goes through the tool layer (M5).

The tool layer keeps the allow-list, robots.txt, the rate limit and the cache.
"""

import html
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

from src.config import settings

logger = logging.getLogger("ingestion_sources")

Fetch = Callable[[str], str]


def fetch_through_tools(url: str) -> str:
    """Return the body of one page, as the tool layer sanitised it."""
    response = httpx.post(
        f"{settings.TOOLS_SERVICE_URL}/fetch", json={"url": url}, timeout=60.0
    )
    response.raise_for_status()
    return response.json()["content"]


def _item(source: str, url: str, title: str, text: str, published: str | None) -> dict[str, Any]:
    return {
        "source": source,
        "url": url,
        "title": html.unescape(title),
        "raw_text": text or title,
        "published_at": published,
        "fetched_at": datetime.now(UTC).isoformat(),
    }


def parse_hackernews(body: str) -> list[dict[str, Any]]:
    return [
        _item(
            "hackernews",
            f"https://news.ycombinator.com/item?id={hit['objectID']}",
            hit.get("title") or "Untitled",
            hit.get("story_text") or "",
            hit.get("created_at"),
        )
        for hit in json.loads(body).get("hits", [])
    ]


def parse_github(body: str) -> list[dict[str, Any]]:
    return [
        _item(
            "github",
            repo["html_url"],
            repo["full_name"],
            f"{repo.get('description') or ''}\n\nTopics: {', '.join(repo.get('topics') or [])}\n"
            f"Stars: {repo.get('stargazers_count', 0)} | Open issues: {repo.get('open_issues_count', 0)}",
            repo.get("created_at"),
        )
        for repo in json.loads(body).get("items", [])
    ]


def parse_stackexchange(body: str) -> list[dict[str, Any]]:
    return [
        _item(
            "stackexchange",
            q["link"],
            q.get("title") or "Untitled",
            q.get("body") or "",
            datetime.fromtimestamp(q["creation_date"], UTC).isoformat(),
        )
        for q in json.loads(body).get("items", [])
    ]


def parse_devto(body: str) -> list[dict[str, Any]]:
    return [
        _item(
            "devto",
            article["url"],
            article.get("title") or "Untitled",
            article.get("description") or "",
            article.get("published_at"),
        )
        for article in json.loads(body)
    ]


def request_plan() -> list[tuple[str, Callable[[str], list[dict[str, Any]]]]]:
    """About 2000 items in 20 requests. GitHub allows 10 searches a minute without a token."""
    plan: list[tuple[str, Callable[[str], list[dict[str, Any]]]]] = []
    for tag in ("show_hn", "ask_hn"):
        for page in range(2):
            url = f"https://hn.algolia.com/api/v1/search?tags={tag}&hitsPerPage=200&page={page}"
            plan.append((url, parse_hackernews))
    for topic in ("developer-tools", "saas", "productivity", "education"):
        url = f"https://api.github.com/search/repositories?q=topic:{topic}&sort=stars&per_page=100"
        plan.append((url, parse_github))
    for site in ("softwareengineering", "softwarerecs", "pm", "webapps"):
        url = (
            "https://api.stackexchange.com/2.3/questions"
            f"?order=desc&sort=votes&site={site}&pagesize=100&filter=withbody"
        )
        plan.append((url, parse_stackexchange))
    for tag in ("showdev", "startup", "productivity", "devops"):
        url = f"https://dev.to/api/articles?tag={tag}&per_page=100&top=365"
        plan.append((url, parse_devto))
    return plan


def collect(fetch: Fetch = fetch_through_tools) -> list[dict[str, Any]]:
    """Run the plan. A source that fails is logged and left out. Nothing is invented."""
    items: dict[str, dict[str, Any]] = {}
    for url, parse in request_plan():
        try:
            for item in parse(fetch(url)):
                items.setdefault(item["url"], item)
        except Exception as exc:
            logger.warning("Skipped %s: %s", url, exc)
    return list(items.values())
