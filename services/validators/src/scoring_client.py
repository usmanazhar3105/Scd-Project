import logging
from pathlib import Path
from typing import Any

import httpx
import yaml

from src.config import settings

logger = logging.getLogger("scoring_client")

RULES_MODEL = "rules-fallback@v1"


class ScoringClient:
    def __init__(self) -> None:
        self.scorer_url = settings.SCORER_SERVICE_URL.rstrip("/")
        self.rubrics_dir = Path(settings.RUBRICS_DIR)

    def rubric_version(self, dimension: str) -> str:
        file_path = self.rubrics_dir / f"{dimension}.yaml"
        version = "unknown"
        if file_path.exists():
            with open(file_path, encoding="utf-8") as f:
                version = str((yaml.safe_load(f) or {}).get("version", version))
        return f"{dimension}@{version}"

    async def call_scorer(
        self,
        dimension: str,
        idea_text: str,
        evidence: list[dict[str, Any]],
        features: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Ask M10 to score one dimension. If M10 gives no valid answer, use the
        computed features alone and label the result as a rule fallback.
        """
        version = self.rubric_version(dimension)
        payload = {
            "dimension": dimension,
            "rubric_version": version,
            "idea_text": idea_text,
            "evidence_items": evidence,
            "features": features,
        }
        known_ids = {e["evidence_id"] for e in evidence}

        try:
            async with httpx.AsyncClient(timeout=settings.SCORER_TIMEOUT_SECONDS) as client:
                res = await client.post(f"{self.scorer_url}/score", json=payload)
            if res.status_code == 200:
                data = res.json()
                cited = [i for i in data.get("evidence_ids", []) if i in known_ids]
                if data.get("score") is not None and cited:
                    return {
                        "score": round(float(data["score"]), 2),
                        "confidence": round(float(data.get("confidence", 0.5)), 2),
                        "reason": str(data.get("reason") or "Scored by M10."),
                        "evidence_ids": cited,
                        "model": data.get("model"),
                        "rubric_version": version,
                        "cost_usd": float(data.get("cost_usd", 0.0)),
                        "fallback": False,
                    }
                error = data.get("error") or "no real evidence id in the answer"
            else:
                error = f"HTTP {res.status_code}"
        except Exception as exc:
            error = str(exc) or type(exc).__name__

        logger.warning("M10 gave no usable score for %s: %s", dimension, error)
        await self._record_fallback()
        score, confidence, reason = rule_score(dimension, features)
        return {
            "score": score,
            "confidence": confidence,
            "reason": reason,
            "evidence_ids": sorted(known_ids),
            "model": RULES_MODEL,
            "rubric_version": version,
            "cost_usd": 0.0,
            "fallback": True,
        }

    async def _record_fallback(self) -> None:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(f"{settings.AGENTOPS_URL.rstrip('/')}/events/fallback")
        except Exception as exc:
            logger.debug("Could not count the fallback in M13: %s", exc)


def rule_score(dimension: str, f: dict[str, Any]) -> tuple[float, float, str]:
    """Score from computed features only: (score, confidence, reason)."""
    n_sources = f.get("n_sources", 0)
    confidence = round(min(0.8, 0.45 + 0.07 * n_sources), 2)

    if dimension == "demand_pain":
        complaints, platforms = f.get("complaint_count", 0), f.get("n_platforms", 0)
        if complaints >= 4 and platforms >= 2:
            score = 4.5
        elif complaints >= 2:
            score = 3.5
        elif complaints == 1:
            score = 2.5
        else:
            score = 1.5
        reason = f"{complaints} complaint(s) found across {platforms} platform(s)."

    elif dimension == "competition":
        count = f.get("competitor_count", 0)
        score = 4.5 if count == 0 else 3.5 if count <= 2 else 2.5 if count <= 4 else 1.5
        reason = f"{count} existing product(s) found in the evidence."

    elif dimension == "differentiation":
        overlap, gaps = f.get("max_overlap", 0.0), f.get("gap_mentions", 0)
        if overlap >= 0.7:
            score = 1.5
        elif overlap >= 0.5:
            score = 2.5
        elif gaps >= 2:
            score = 4.0
        elif gaps == 1:
            score = 3.5
        else:
            score = 3.0
        reason = f"Closest product overlaps {overlap:.0%}. {gaps} item(s) mention a gap."

    elif dimension == "feasibility":
        ratio, match = f.get("feasibility_ratio", 0.0), f.get("skills_match_ratio", 0.0)
        if ratio >= 1.5 and match >= 0.5:
            score = 4.5
        elif ratio >= 1.0:
            score = 4.0 if match >= 0.5 else 3.0
        else:
            score = 1.0
        reason = (
            f"{f.get('hours_available_total', 0)} hours available for about "
            f"{f.get('estimated_effort_hours', 0)} hours of work. Skill match {match:.0%}."
        )

    elif dimension == "learning":
        new, interests = len(f.get("new_skills", [])), len(f.get("interest_matches", []))
        score = min(5.0, 2.5 + 0.5 * min(new, 3) + (1.0 if interests else 0.0))
        reason = f"{new} new skill(s) and {interests} matching interest(s)."

    elif dimension == "risk":
        count = f.get("risk_factors_count", 0)
        if f.get("blocker"):
            score, reason = 0.0, f"Blocker: {f['blocker']}."
        else:
            score = 4.5 if count == 0 else 3.5 if count <= 2 else 2.0
            reason = f"{count} legal, privacy or platform concern(s) found."

    else:
        return 2.5, 0.3, "No rule for this dimension."

    return score, confidence, f"{reason} (Rule fallback: no model answer.)"


scoring_client = ScoringClient()
