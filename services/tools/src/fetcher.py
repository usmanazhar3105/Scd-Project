import json
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
from fastapi import HTTPException, status

from src.allowlist import extract_domain, is_domain_allowed
from src.auth import auth_headers
from src.config import settings
from src.rate_limiter import enforce_domain_rate_limit, is_in_backoff, trigger_backoff
from src.redis_client import redis_manager
from src.robots import is_url_allowed_by_robots
from src.sanitizer import sanitize_content
from src.schemas import FetchResponse


async def _get_following_redirects(url: str) -> httpx.Response:
    """Follow redirects by hand, so each new address passes the same checks."""
    current = url
    async with httpx.AsyncClient(
        timeout=settings.REQUEST_TIMEOUT_SECONDS, follow_redirects=False
    ) as client:
        for _ in range(settings.MAX_REDIRECTS + 1):
            host = extract_domain(current)
            headers = {"User-Agent": settings.USER_AGENT} | await auth_headers(host)
            response = await client.get(current, headers=headers)
            location = response.headers.get("location")
            if not (300 <= response.status_code < 400 and location):
                return response
            current = urljoin(current, location)
            if not current.startswith(("http://", "https://")) or not is_domain_allowed(current):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN, f"Redirect to '{current}' is not in the allowed list."
                )
            if not await is_url_allowed_by_robots(current):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN, f"Redirect to '{current}' is disallowed by robots.txt."
                )
            await enforce_domain_rate_limit(extract_domain(current))
    raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Too many redirects for '{url}'.")


async def fetch_url(url: str) -> FetchResponse:
    # 1. Check Domain Allow-List
    if not is_domain_allowed(url):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Domain for '{url}' is not in the allowed list (hackernews, github.com, reddit.com, producthunt.com).",
        )

    domain = extract_domain(url)

    # 2. Check Back-Off State (from previous 429)
    if is_in_backoff(domain):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Domain '{domain}' is currently in back-off mode due to previous 429 Too Many Requests response.",
        )

    # 3. Check Robots.txt
    allowed_by_robots = await is_url_allowed_by_robots(url)
    if not allowed_by_robots:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access to '{url}' is disallowed by robots.txt for User-Agent '{settings.USER_AGENT}'.",
        )

    # 4. Check Response Cache in Redis
    cache_key = f"fetch:cache:{url}"
    cached_payload = await redis_manager.get(cache_key)
    if cached_payload:
        try:
            cached_data = json.loads(cached_payload)
            return FetchResponse(
                url=cached_data["url"],
                content=cached_data["content"],
                fetched_at=datetime.fromisoformat(cached_data["fetched_at"]),
                sanitised=cached_data["sanitised"],
            )
        except Exception:
            pass

    # 5. Enforce Per-Domain Rate Limit (Max 1 req/sec)
    await enforce_domain_rate_limit(domain)

    # 6. Execute HTTP Request
    try:
        response = await _get_following_redirects(url)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Network error while fetching '{url}': {str(exc)}",
        ) from exc

    # Handle 429 Rate Limit Response -> Trigger Domain Backoff
    if response.status_code == 429:
        trigger_backoff(domain, settings.BACKOFF_DURATION_SECONDS)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Target domain '{domain}' returned 429 Too Many Requests. Entered back-off mode.",
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Target server returned HTTP {response.status_code} for '{url}'.",
        )

    # 7. Prompt Injection Sanitization
    raw_content = response.text
    clean_content, was_sanitised = sanitize_content(raw_content)

    fetched_at = datetime.now(UTC)
    fetch_result = FetchResponse(
        url=url,
        content=clean_content,
        fetched_at=fetched_at,
        sanitised=was_sanitised,
    )

    # 8. Cache Response with TTL
    cache_record = {
        "url": url,
        "content": clean_content,
        "fetched_at": fetched_at.isoformat(),
        "sanitised": was_sanitised,
    }
    await redis_manager.set(
        cache_key, json.dumps(cache_record), ex=settings.CACHE_TTL_SECONDS
    )

    return fetch_result
