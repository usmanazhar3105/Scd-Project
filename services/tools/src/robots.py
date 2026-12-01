import urllib.parse
from urllib.robotparser import RobotFileParser

import httpx

from src.allowlist import extract_domain
from src.config import settings
from src.redis_client import redis_manager


async def fetch_robots_txt(domain: str, scheme: str = "https") -> str:
    """Fetch robots.txt for a given domain."""
    robots_url = f"{scheme}://{domain}/robots.txt"
    try:
        async with httpx.AsyncClient(
            timeout=settings.REQUEST_TIMEOUT_SECONDS
        ) as client:
            res = await client.get(
                robots_url, headers={"User-Agent": settings.USER_AGENT}
            )
            if res.status_code == 200:
                return res.text
    except Exception:
        pass
    return ""


async def is_url_allowed_by_robots(url: str) -> bool:
    """
    Check if the URL is allowed by robots.txt for User-Agent: idea-validator-bot/1.0.
    Caches robots.txt content in Redis/memory with ROBOTS_CACHE_TTL_SECONDS.
    """
    parsed = urllib.parse.urlparse(url)
    domain = extract_domain(url)
    scheme = parsed.scheme or "https"
    cache_key = f"robots:{domain}"

    # Check cache
    robots_content = await redis_manager.get(cache_key)
    if robots_content is None:
        robots_content = await fetch_robots_txt(domain, scheme)
        await redis_manager.set(
            cache_key, robots_content, ex=settings.ROBOTS_CACHE_TTL_SECONDS
        )

    if not robots_content.strip():
        # No robots.txt found or empty -> allowed by default
        return True

    # Parse robots.txt
    rp = RobotFileParser()
    rp.parse(robots_content.splitlines())

    # Check for bot user agent, then fallback to wildcard '*'
    can_bot = rp.can_fetch(settings.USER_AGENT, url)
    return can_bot is not False
