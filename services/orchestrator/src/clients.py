"""HTTP calls to the other services. A failed call raises. Nothing is invented."""

from typing import Any

import httpx

from src.config import settings


class ServiceError(RuntimeError):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


async def request(
    method: str, url: str, payload: Any = None, timeout: float | None = None
) -> Any:
    try:
        async with httpx.AsyncClient(
            timeout=timeout or settings.STEP_TIMEOUT_SECONDS
        ) as client:
            response = await client.request(method, url, json=payload)
    except httpx.HTTPError as exc:
        raise ServiceError(f"{url} is unreachable: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        # A 4xx answer will not change on a retry, except for "too many requests".
        retryable = response.status_code >= 500 or response.status_code == 429
        raise ServiceError(
            f"{url} answered HTTP {response.status_code}: {response.text[:200]}",
            retryable,
        )
    return response.json()


async def screen_input(text: str) -> None:
    await request("POST", f"{settings.CRITIC_URL}/screen", {"text": text})


async def score_idea(idea: dict, profile: dict, run_id: str) -> dict:
    return await request(
        "POST",
        f"{settings.VALIDATORS_URL}/score-idea",
        {"idea": idea, "profile": profile, "run_id": run_id},
        timeout=settings.SCORING_TIMEOUT_SECONDS,
    )


async def verdict(payload: dict, what_if: bool = False) -> dict:
    path = "whatif" if what_if else "verdict"
    return await request("POST", f"{settings.VERDICT_URL}/{path}", payload)


async def check_claims(claims: list[dict]) -> list[dict]:
    data = await request(
        "POST", f"{settings.CRITIC_URL}/check", {"claims": claims}
    )
    return data["results"]


async def challenge_claim(claim: str, evidence_ids: list[str], idea: str) -> dict:
    return await request(
        "POST",
        f"{settings.CRITIC_URL}/challenge",
        {"claim": claim, "evidence_ids": evidence_ids, "idea": idea},
    )


async def approval_required(cost: float) -> bool:
    try:
        data = await request(
            "POST",
            f"{settings.CRITIC_URL}/approval-required",
            {"estimated_cost": cost},
            timeout=5.0,
        )
    except ServiceError:
        # With no answer, apply the same rule here.
        return cost > settings.APPROVAL_THRESHOLD_USD
    return bool(data["requires_approval"])


async def scout(name: str, query: str, limit: int) -> list[dict]:
    data = await request(
        "POST",
        f"{settings.SCOUTS_URL}/fetch",
        {"scout": name, "query": query, "limit": limit},
        timeout=settings.SCORING_TIMEOUT_SECONDS,
    )
    return data["items"]


async def ingest(items: list[dict]) -> dict:
    return await request(
        "POST",
        f"{settings.KB_URL}/ingest",
        {"items": items},
        timeout=settings.SCORING_TIMEOUT_SECONDS,
    )


async def gaps() -> list[dict]:
    data = await request(
        "GET", f"{settings.ANALYST_URL}/gaps", timeout=settings.DISCOVER_TIMEOUT_SECONDS
    )
    return data["gaps"]


async def generate_ideas(found_gaps: list[dict], profile: dict) -> dict:
    return await request(
        "POST",
        f"{settings.IDEATION_URL}/generate",
        {"gaps": found_gaps, "profile": profile, "max_rounds": 3},
        timeout=settings.DISCOVER_TIMEOUT_SECONDS,
    )


async def send_trace(record: dict) -> None:
    await request("POST", f"{settings.AGENTOPS_URL}/trace", record, timeout=5.0)


async def read_trace(run_id: str) -> list[dict]:
    data = await request(
        "GET", f"{settings.AGENTOPS_URL}/runs/{run_id}/trace", timeout=5.0
    )
    return data["traces"]


async def service_versions() -> dict[str, str]:
    """Rubric and weight versions in use. The gateway puts them in cache keys."""
    validators = await request("GET", f"{settings.VALIDATORS_URL}/ready", timeout=5.0)
    engine = await request("GET", f"{settings.VERDICT_URL}/ready", timeout=5.0)
    return {
        "rubrics": ",".join(sorted(validators["rubric_versions"].values())),
        "weights": engine["weights_version"],
    }
