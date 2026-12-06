import json
import logging
from datetime import UTC, datetime
from urllib.parse import quote_plus

from src.schemas import RawItem
from src.scouts.base import BaseScout
from src.tools_client import call_m5_fetch


class GitHubScout(BaseScout):
    """
    GitHub Scout:
    Queries GitHub REST API for trending repositories,
    fetches via M5 /fetch, and extracts
    name, description, stars, language, and topics.
    """

    async def run(self, limit: int = 10, query: str = "") -> list[RawItem]:
        items: list[RawItem] = []

        # Target GitHub REST Search API for high-star active repositories
        terms = quote_plus(query) if query else "stars:>50"
        search_url = f"https://api.github.com/search/repositories?q={terms}&sort=stars&order=desc&per_page={limit}"

        try:
            fetch_res = await call_m5_fetch(search_url)
            data = json.loads(fetch_res.get("content", "{}"))
            repo_list = data.get("items", [])

            now_iso = datetime.now(UTC).isoformat()
            for repo in repo_list[:limit]:
                name = repo.get("full_name") or repo.get("name", "Unknown Repo")
                url = repo.get("html_url", f"https://github.com/{name}")
                description = repo.get("description") or "No description provided."
                stars = repo.get("stargazers_count", 0)
                language = repo.get("language") or "Unspecified"
                topics = ", ".join(repo.get("topics", [])) or "None"

                raw_text = (
                    f"{description}\n\n"
                    f"Stars: {stars}\n"
                    f"Language: {language}\n"
                    f"Topics: {topics}\n"
                    f"Forks: {repo.get('forks_count', 0)}"
                )

                published_at = repo.get("created_at") or repo.get("updated_at")

                items.append(
                    RawItem(
                        source="github",
                        url=url,
                        title=name,
                        raw_text=raw_text,
                        published_at=published_at,
                        fetched_at=fetch_res.get("fetched_at", now_iso),
                    )
                )
        except Exception as exc:
            logging.getLogger("scout_github").warning("GitHub search failed: %s", exc)

        return items
