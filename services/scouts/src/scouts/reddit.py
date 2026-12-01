import json
from datetime import UTC, datetime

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

    async def run(self, limit: int = 10) -> list[RawItem]:
        items: list[RawItem] = []
        per_sub_limit = max(1, limit // len(self.SUBREDDITS))

        now_iso = datetime.now(UTC).isoformat()

        for sub in self.SUBREDDITS:
            sub_url = f"https://www.reddit.com/r/{sub}/hot.json?limit={per_sub_limit}"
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
            except Exception:
                continue

        return items
