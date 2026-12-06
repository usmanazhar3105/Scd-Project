import json
import logging
from datetime import UTC, datetime
from urllib.parse import quote_plus

from src.config import settings
from src.schemas import RawItem
from src.scouts.base import BaseScout
from src.tools_client import call_m5_fetch


class RedditScout(BaseScout):
    """
    Reddit Scout:
    Fetches hot posts from r/startups, r/SideProject, and r/entrepreneur via M5 /fetch,
    and extracts title, selftext, url, and upvotes.
    """

    SUBREDDITS = ["startups", "SideProject", "entrepreneur"]

    async def run(self, limit: int = 10, query: str = "") -> list[RawItem]:
        items: list[RawItem] = []
        per_sub_limit = max(1, limit // len(self.SUBREDDITS))

        now_iso = datetime.now(UTC).isoformat()

        # With API credentials, use the official OAuth host. The tool layer adds the token.
        host = "https://oauth.reddit.com" if settings.REDDIT_CLIENT_ID else "https://www.reddit.com"

        for sub in self.SUBREDDITS:
            if query:
                path = f"/r/{sub}/search.json?q={quote_plus(query)}&restrict_sr=1&limit={per_sub_limit}"
            else:
                path = f"/r/{sub}/hot.json?limit={per_sub_limit}"
            sub_url = host + path
            try:
                fetch_res = await call_m5_fetch(sub_url)
                data = json.loads(fetch_res.get("content", "{}"))
                children = data.get("data", {}).get("children", [])

                for post in children:
                    pdata = post.get("data", {})
                    title = pdata.get("title", "Untitled Reddit Post")
                    selftext = pdata.get("selftext", "")
                    permalink = pdata.get("permalink", "")
                    full_url = (
                        f"https://reddit.com{permalink}"
                        if permalink
                        else f"https://reddit.com/r/{sub}"
                    )
                    upvotes = pdata.get("ups", 0)
                    comments = pdata.get("num_comments", 0)

                    raw_text = (
                        f"{selftext}\n\n"
                        f"Subreddit: r/{sub}\n"
                        f"Upvotes: {upvotes}\n"
                        f"Comments: {comments}\n"
                        f"Author: {pdata.get('author', 'unknown')}"
                    ).strip()

                    created_utc = pdata.get("created_utc")
                    published_at = None
                    if created_utc:
                        published_at = datetime.fromtimestamp(
                            created_utc, UTC
                        ).isoformat()

                    items.append(
                        RawItem(
                            source="reddit",
                            url=full_url,
                            title=title,
                            raw_text=raw_text,
                            published_at=published_at,
                            fetched_at=fetch_res.get("fetched_at", now_iso),
                        )
                    )

                    if len(items) >= limit:
                        return items
            except Exception as exc:
                logging.getLogger("scout_reddit").warning("r/%s failed: %s", sub, exc)
                continue

        return items
