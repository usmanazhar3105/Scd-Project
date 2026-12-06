"""Steps that all four scorer agents share."""

import asyncio
import re
import time
from typing import Any

from src.kb_client import KBError, kb_client
from src.schemas import DimensionScore, EvidenceItem, IdeaInput, ProfileInput
from src.scoring_client import scoring_client
from src.tracer import tracer

STOPWORDS = {
    "that", "this", "with", "from", "your", "they", "them", "their", "have", "will",
    "what", "when", "which", "into", "about", "more", "than", "also", "using", "used",
    "app", "tool", "platform", "system", "service", "users", "user", "helps", "help",
}


def significant_words(text: str) -> set[str]:
    return {
        w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 3 and w not in STOPWORDS
    }


def count_matching(evidence: list[dict[str, Any]], pattern: str) -> int:
    regex = re.compile(pattern, re.IGNORECASE)
    return sum(1 for e in evidence if regex.search(f"{e.get('title') or ''} {e.get('quote', '')}"))


def common_features(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "n_sources": len({e.get("url") or e.get("card_id") for e in evidence}),
        "n_platforms": len({e.get("source") for e in evidence}),
    }


class ScorerAgent:
    """
    One agent with its own search query, features and output.
    An agent can own more than one dimension.
    """

    name = ""
    dimensions: tuple[str, ...] = ()
    top_k = 8

    def query(self, idea: IdeaInput) -> str:
        raise NotImplementedError

    def features(
        self, idea: IdeaInput, profile: ProfileInput, evidence: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        raise NotImplementedError

    async def run(
        self, idea: IdeaInput, profile: ProfileInput, run_id: str
    ) -> tuple[list[DimensionScore], list[EvidenceItem], float, int]:
        """Return (scores, evidence, cost in USD, number of fallbacks)."""
        start = time.perf_counter()
        error = None
        try:
            found = await kb_client.search(self.query(idea), idea.niche, self.top_k)
        except KBError as exc:
            found, error = [], str(exc)
        evidence = [e for e in found if e.get("evidence_id")]

        await tracer.trace(
            run_id=run_id,
            agent=self.name,
            kind="tool_call",
            tool="search_kb",
            input_summary=self.query(idea),
            output_summary=f"{len(evidence)} evidence item(s)",
            latency_ms=(time.perf_counter() - start) * 1000,
            error=error,
        )
        if error:
            raise KBError(error)

        if not evidence:
            # Without evidence the scorer abstains. It does not guess.
            return (
                [
                    DimensionScore(
                        dimension=d,
                        reason="Abstaining: no relevant evidence in the knowledge base.",
                        rubric_version=scoring_client.rubric_version(d),
                    )
                    for d in self.dimensions
                ],
                [],
                0.0,
                0,
            )

        features = self.features(idea, profile, evidence)
        idea_text = f"{idea.title}\n{idea.description}"
        start = time.perf_counter()
        results = await asyncio.gather(
            *(
                scoring_client.call_scorer(d, idea_text, evidence, features[d])
                for d in self.dimensions
            )
        )

        scores = []
        for dimension, result in zip(self.dimensions, results, strict=True):
            scores.append(
                DimensionScore(
                    dimension=dimension,
                    score=result["score"],
                    confidence=result["confidence"],
                    evidence_ids=result["evidence_ids"],
                    features=features[dimension],
                    reason=result["reason"],
                    rubric_version=result["rubric_version"],
                    model=result["model"],
                )
            )
            await tracer.trace(
                run_id=run_id,
                agent=self.name,
                kind="llm_call",
                tool=f"score_{dimension}",
                input_summary=idea_text,
                output_summary=f"score {result['score']}, confidence {result['confidence']}",
                latency_ms=(time.perf_counter() - start) * 1000,
                cost_usd=result["cost_usd"],
                model=result["model"],
                error="model fallback" if result["fallback"] else None,
            )

        items = [EvidenceItem.model_validate(e) for e in evidence]
        return (
            scores,
            items,
            sum(r["cost_usd"] for r in results),
            sum(1 for r in results if r["fallback"]),
        )
