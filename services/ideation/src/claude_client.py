import json
import logging
import re
import time
from typing import Any

from src.config import settings
from src.errors import ModelUnavailable

logger = logging.getLogger("claude_client")


def extract_json_from_text(text: str) -> Any:
    """Extract JSON from raw text, stripping any markdown backticks."""
    text_clean = text.strip()
    if "```json" in text_clean:
        pattern = r"```json\s*(.*?)\s*```"
        match = re.search(pattern, text_clean, re.DOTALL)
        if match:
            text_clean = match.group(1).strip()
    elif "```" in text_clean:
        pattern = r"```\s*(.*?)\s*```"
        match = re.search(pattern, text_clean, re.DOTALL)
        if match:
            text_clean = match.group(1).strip()

    return json.loads(text_clean)


class ClaudeClient:
    def __init__(self) -> None:
        self.api_key = settings.ANTHROPIC_API_KEY
        self.model = settings.CLAUDE_MODEL
        self._client: Any = None
        if self.api_key:
            try:
                import anthropic
                self._client = anthropic.AsyncAnthropic(api_key=self.api_key)
                logger.info(f"Initialized Anthropic client for model {self.model}")
            except Exception as exc:
                logger.warning(f"Could not initialize Anthropic client: {exc}")
                self._client = None

    async def call_claude(
        self,
        system_prompt: str,
        user_message: str,
    ) -> tuple[str, float, float]:
        """
        Call the configured Claude model.
        Returns: (raw_response_text, latency_seconds, cost_usd)
        """
        if self._client is None:
            raise ModelUnavailable("No language model is configured. Set ANTHROPIC_API_KEY.")

        start_time = time.perf_counter()
        try:
            response = await self._client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )
        except Exception as exc:
            raise ModelUnavailable(f"The language model call failed: {exc}") from exc

        latency = time.perf_counter() - start_time
        cost = (response.usage.input_tokens * 3.0 + response.usage.output_tokens * 15.0) / 1_000_000
        return response.content[0].text, round(latency, 3), round(cost, 6)


claude_client = ClaudeClient()
