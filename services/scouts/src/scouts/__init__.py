from src.scouts.base import BaseScout
from src.scouts.github import GitHubScout
from src.scouts.hackernews import HackerNewsScout
from src.scouts.reddit import RedditScout

SCOUT_REGISTRY: dict[str, type[BaseScout]] = {
    "hackernews": HackerNewsScout,
    "github": GitHubScout,
    "reddit": RedditScout,
}


def get_scout(name: str) -> BaseScout:
    """Instantiate scout by name ('hackernews', 'github', 'reddit')."""
    scout_cls = SCOUT_REGISTRY.get(name.lower())
    if not scout_cls:
        raise ValueError(
            f"Unknown scout '{name}'. Available scouts: {list(SCOUT_REGISTRY.keys())}"
        )
    return scout_cls()


__all__ = [
    "BaseScout",
    "HackerNewsScout",
    "GitHubScout",
    "RedditScout",
    "SCOUT_REGISTRY",
    "get_scout",
]
