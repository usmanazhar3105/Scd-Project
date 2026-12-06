"""One client for the hosted model: any OpenAI-compatible API (for example Groq) or Anthropic.

Set LLM_BASE_URL and LLM_API_KEY to use an OpenAI-compatible API. Otherwise ANTHROPIC_API_KEY is used.
"""

import os
from types import SimpleNamespace
from typing import Any

import httpx


class OpenAICompatClient:
    """Offers the small part of the Anthropic client that this service calls."""

    def __init__(self, base_url: str, api_key: str, timeout: float) -> None:
        self.base_url, self.api_key, self.timeout = base_url.rstrip("/"), api_key, timeout
        self.messages = self

    async def create(self, *, model: str, max_tokens: int, system: str, messages: list[dict], **extra: Any) -> Any:
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, *messages],
            **extra,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
        data = response.json()
        usage = data.get("usage", {})
        return SimpleNamespace(
            content=[SimpleNamespace(text=data["choices"][0]["message"]["content"])],
            usage=SimpleNamespace(
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
            ),
        )


def make_client(timeout: float = 60.0) -> Any:
    """The configured client, or None when no key is set."""
    base_url, key = os.getenv("LLM_BASE_URL"), os.getenv("LLM_API_KEY")
    if base_url and key:
        return OpenAICompatClient(base_url, key, timeout)
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic

        return anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"], timeout=timeout)
    return None
