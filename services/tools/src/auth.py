"""Credentials for official APIs. They are added per host and never forwarded."""

import time

import httpx

from src.config import settings

_reddit_token: tuple[str, float] = ("", 0.0)


async def _reddit_bearer() -> str:
    global _reddit_token
    token, expires = _reddit_token
    if time.time() < expires:
        return token
    async with httpx.AsyncClient(timeout=settings.REQUEST_TIMEOUT_SECONDS) as client:
        res = await client.post(
            "https://www.reddit.com/api/v1/access_token",
            data={"grant_type": "client_credentials"},
            auth=(settings.REDDIT_CLIENT_ID, settings.REDDIT_CLIENT_SECRET),
            headers={"User-Agent": settings.USER_AGENT},
        )
        res.raise_for_status()
    data = res.json()
    _reddit_token = (data["access_token"], time.time() + data.get("expires_in", 3600) - 60)
    return _reddit_token[0]


async def auth_headers(host: str) -> dict[str, str]:
    if host == "api.github.com" and settings.GITHUB_TOKEN:
        return {"Authorization": f"Bearer {settings.GITHUB_TOKEN}"}
    if host == "oauth.reddit.com" and settings.REDDIT_CLIENT_ID and settings.REDDIT_CLIENT_SECRET:
        return {"Authorization": f"Bearer {await _reddit_bearer()}"}
    return {}
