import json
import logging
import re
from typing import Any

from src.config import settings

logger = logging.getLogger("critic_claude")


def _extract_json(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    for pattern in (r"```json\s*(.*?)\s*```", r"```\s*(.*?)\s*```"):
        m = re.search(pattern, cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()
            break
    return json.loads(cleaned)


def _deterministic_verify(claim_text: str, evidence_text: str) -> dict[str, Any]:
    """Offline fallback: keyword-based heuristic."""
    claim_lower = claim_text.lower()
    ev_lower = evidence_text.lower()

    # Look for overlap of key noun/verb stems
    claim_words = set(re.findall(r"\b\w{4,}\b", claim_lower))
    ev_words = set(re.findall(r"\b\w{4,}\b", ev_lower))
    overlap = claim_words & ev_words

    if len(overlap) >= 3:
        return {"supported": True, "reason": f"Evidence overlaps claim on: {', '.join(list(overlap)[:5])}."}
    return {"supported": False, "reason": "Evidence does not substantially corroborate the claim."}


def _deterministic_argue(claim: str, idea: str, evidence_text: str) -> str:
    """Offline fallback: produce a generic objection."""
    return (
        f"Objection: The claim '{claim[:80]}' may be overstated. "
        "Existing solutions or market constraints may make this harder than assumed."
    )


class ClaudeCritic:
    def __init__(self) -> None:
        self.api_key = settings.ANTHROPIC_API_KEY
        self.model = settings.CLAUDE_MODEL
        self._client: Any = None
        if self.api_key:
            try:
                import anthropic
                self._client = anthropic.AsyncAnthropic(api_key=self.api_key)
                logger.info("Anthropic client initialized for critic.")
            except Exception as exc:
                logger.warning("Could not initialize Anthropic client: %s", exc)

    async def _invoke(self, system: str, user: str) -> str:
        if self._client is not None:
            try:
                resp = await self._client.messages.create(
                    model=self.model,
                    max_tokens=512,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return resp.content[0].text
            except Exception as exc:
                logger.warning("Claude API error in critic: %s — using fallback.", exc)
        return "__fallback__"

    async def verify_claim(self, claim_text: str, evidence_text: str) -> dict[str, Any]:
        """Return {supported: bool, reason: str}."""
        system = (
            "You are a rigorous fact-checker. "
            "Given a claim and evidence, decide if the evidence supports the claim. "
            'Reply with valid JSON only: {"supported": bool, "reason": string}'
        )
        user = f"Claim:\n{claim_text}\n\nEvidence:\n{evidence_text}"

        raw = await self._invoke(system, user)
        if raw == "__fallback__":
            return _deterministic_verify(claim_text, evidence_text)

        try:
            return _extract_json(raw)
        except Exception:
            logger.warning("Invalid JSON from Claude verify_claim, using fallback.")
            return _deterministic_verify(claim_text, evidence_text)

    async def argue_against(self, claim: str, idea: str, evidence_text: str) -> str:
        """Return a plain-text objection to the claim."""
        system = (
            "You are a skeptic. Given a claim about a startup idea and supporting evidence, "
            "produce one sharp objection explaining why the claim might be wrong or overstated. "
            "Reply with plain text only — no JSON, no markdown."
        )
        user = (
            f"Idea: {idea}\n\nClaim: {claim}\n\nEvidence:\n{evidence_text}\n\n"
            "What is the strongest objection to this claim?"
        )

        raw = await self._invoke(system, user)
        if raw == "__fallback__":
            return _deterministic_argue(claim, idea, evidence_text)
        return raw.strip()


claude_critic = ClaudeCritic()
