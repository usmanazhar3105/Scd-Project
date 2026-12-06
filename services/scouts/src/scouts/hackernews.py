import json
import logging
from datetime import UTC, datetime
from urllib.parse import quote_plus

from src.schemas import RawItem
from src.scouts.base import BaseScout
from src.tools_client import call_m5_fetch


class HackerNewsScout(BaseScout):
    """
    HackerNews Scout:
    Queries Firebase API for 'Show HN' and 'Ask HN' story IDs,
    fetches individual story details via M5 /fetch, and extracts
    title, url, text, score, and comment count.
    """

    async def search(self, query: str, limit: int) -> list[RawItem]:
        """Search stories with the official Hacker News search API."""
        url = f"https://hn.algolia.com/api/v1/search?query={quote_plus(query)}&tags=story&hitsPerPage={limit}"
        try:
            res = await call_m5_fetch(url)
            hits = json.loads(res.get("content", "{}")).get("hits", [])
        except Exception as exc:
            logging.getLogger("scout_hackernews").warning("Search failed: %s", exc)
            return []
        now = datetime.now(UTC).isoformat()
        return [
            RawItem(
                source="hackernews",
                url=hit.get("url") or f"https://news.ycombinator.com/item?id={hit['objectID']}",
                title=hit.get("title") or "Untitled",
                raw_text=(
                    f"{hit.get('story_text') or hit.get('title') or ''}\n\n"
                    f"Score: {hit.get('points') or 0} | Comments: {hit.get('num_comments') or 0}"
                ),
                published_at=hit.get("created_at"),
                fetched_at=res.get("fetched_at", now),
            )
            for hit in hits[:limit]
        ]

    async def run(self, limit: int = 10, query: str = "") -> list[RawItem]:
        if query:
            return await self.search(query, limit)
        items: list[RawItem] = []
        half_limit = max(1, limit // 2)

        # 1. Fetch Show HN & Ask HN IDs via M5 /fetch
        story_endpoints = [
            ("https://hacker-news.firebaseio.com/v0/showstories.json", half_limit),
            (
                "https://hacker-news.firebaseio.com/v0/askstories.json",
                limit - half_limit,
            ),
        ]

        target_ids: list[int] = []
        for endpoint, count in story_endpoints:
            try:
                fetch_res = await call_m5_fetch(endpoint)
                id_list = json.loads(fetch_res.get("content", "[]"))
                if isinstance(id_list, list):
                    target_ids.extend(id_list[:count])
            except Exception:
                continue

        # 2. Fetch details for each item via M5 /fetch
        now_iso = datetime.now(UTC).isoformat()
        for item_id in target_ids:
            item_url = f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json"
            try:
                item_res = await call_m5_fetch(item_url)
                data = json.loads(item_res.get("content", "{}"))

                if not data or data.get("type") not in ("story", "job"):
                    continue

                title = data.get("title", f"Hacker News Item #{item_id}")
                hn_url = f"https://news.ycombinator.com/item?id={item_id}"
                story_url = data.get("url") or hn_url

                score = data.get("score", 0)
                comments_count = data.get("descendants", 0)
                story_text = data.get("text", "")

                raw_text = (
                    f"{story_text}\n\nScore: {score} | Comments: {comments_count} | By: {data.get('by', 'unknown')}"
                ).strip()

                published_at = None
                if "time" in data:
                    published_at = datetime.fromtimestamp(data["time"], UTC).isoformat()

                items.append(
                    RawItem(
                        source="hackernews",
                        url=story_url,
                        title=title,
                        raw_text=raw_text,
                        published_at=published_at,
                        fetched_at=item_res.get("fetched_at", now_iso),
                    )
                )
            except Exception:
                continue

        return items
