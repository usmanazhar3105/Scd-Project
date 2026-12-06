"""
Model backends for M10, in order:
1. the fine-tuned model, served with an OpenAI-compatible API (for example Ollama);
2. the hosted model, as the fallback.
There is no keyword fallback here. With no model, the caller gets an error.
"""

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from src.config import settings
from src.schemas import ModelScoreOutput

logger = logging.getLogger("scorer_backends")


@dataclass
class Reply:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class Backend:
    name: str
    call: Callable[[str, str], Awaitable[Reply]]
    usd_per_mtok_in: float = 0.0
    usd_per_mtok_out: float = 0.0


@dataclass
class Result:
    output: ModelScoreOutput
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    used_fallback: bool


def extract_json(raw_text: str) -> dict[str, Any]:
    """Read a JSON object, with or without a markdown fence."""
    cleaned = raw_text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(1).strip()
    return json.loads(cleaned)


async def call_finetuned(system: str, user: str) -> Reply:
    async with httpx.AsyncClient(timeout=settings.MODEL_TIMEOUT_SECONDS) as client:
        response = await client.post(
            f"{settings.SCORER_MODEL_URL.rstrip('/')}/v1/chat/completions",
            json={
                "model": settings.SCORER_MODEL_NAME,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": 0,
                "max_tokens": 400,
            },
        )
        response.raise_for_status()
    data = response.json()
    usage = data.get("usage", {})
    return Reply(
        data["choices"][0]["message"]["content"],
        usage.get("prompt_tokens", 0),
        usage.get("completion_tokens", 0),
    )


async def call_hosted(system: str, user: str) -> Reply:
    import anthropic

    client = anthropic.AsyncAnthropic(
        api_key=settings.ANTHROPIC_API_KEY, timeout=settings.MODEL_TIMEOUT_SECONDS
    )
    response = await client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=1024,
        temperature=0,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return Reply(
        response.content[0].text,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )


def configured_backends() -> list[Backend]:
    backends = []
    if settings.SCORER_MODEL_URL:
        backends.append(Backend(settings.SCORER_MODEL_NAME, call_finetuned))
    if settings.ANTHROPIC_API_KEY:
        backends.append(
            Backend(
                settings.CLAUDE_MODEL,
                call_hosted,
                settings.HOSTED_USD_PER_MTOK_IN,
                settings.HOSTED_USD_PER_MTOK_OUT,
            )
        )
    return backends


async def score_with_fallback(
    system: str, user: str, known_ids: set[str]
) -> Result | None:
    """
    Try each backend twice. A reply is valid when it matches the schema and
    cites at least one real evidence id. Return None when no reply is valid.
    """
    tokens_in = tokens_out = 0
    cost = 0.0
    for position, backend in enumerate(configured_backends()):
        prompt = user
        for attempt in (1, 2):
            try:
                reply = await backend.call(system, prompt)
                tokens_in += reply.tokens_in
                tokens_out += reply.tokens_out
                cost += (
                    reply.tokens_in * backend.usd_per_mtok_in
                    + reply.tokens_out * backend.usd_per_mtok_out
                ) / 1_000_000
                output = ModelScoreOutput.model_validate(extract_json(reply.text))
                cited = [i for i in output.evidence_ids if i in known_ids]
                if known_ids and not cited:
                    raise ValueError("no real evidence id in the reply")
                return Result(
                    output=output.model_copy(update={"evidence_ids": cited}),
                    model=backend.name,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    cost_usd=round(cost, 6),
                    used_fallback=position > 0,
                )
            except Exception as exc:
                logger.warning("%s attempt %d failed: %s", backend.name, attempt, exc)
                prompt = (
                    f"{user}\n\nYour last reply was invalid. Reply with one JSON object "
                    "with the keys score, confidence, evidence_ids and reason."
                )
    return None
