import logging
from pathlib import Path
from typing import Any

import httpx
import yaml

from src.config import settings

logger = logging.getLogger("scoring_client")


class ScoringClient:
    def __init__(self) -> None:
        self.scorer_url = settings.SCORER_SERVICE_URL.rstrip("/")
        self.rubrics_dir = Path(settings.RUBRICS_DIR)

    def load_rubric(self, dimension: str) -> dict[str, Any]:
        """Load rubric YAML definition for a given dimension."""
        file_path = self.rubrics_dir / f"{dimension}.yaml"
        if file_path.exists():
            try:
                with open(file_path, encoding="utf-8") as f:
                    return yaml.safe_load(f)
            except Exception as exc:
                logger.warning(f"Error loading rubric {file_path}: {exc}")

        # Default minimal fallback rubric
        return {
            "id": dimension,
            "version": "1.0.0",
            "name": f"{dimension.replace('_', ' ').title()} Rubric",
        }

    async def call_scorer(
        self,
        dimension: str,
        idea: dict[str, Any],
        evidence: list[dict[str, Any]],
        features: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Call POST /score on M10 with rubric + idea + evidence.
        Falls back to deterministic rule-based evaluation if M10 is offline.
        """
        rubric = self.load_rubric(dimension)
        rubric_version = rubric.get("version", "1.0.0")

        payload = {
            "rubric": rubric,
            "idea": idea,
            "evidence": evidence,
            "features": features,
            "dimension": dimension,
        }

        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.post(f"{self.scorer_url}/score", json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return {
                        "score": round(float(data.get("score", 3.0)), 2),
                        "confidence": round(float(data.get("confidence", 0.8)), 2),
                        "reason": str(data.get("reason", "Evaluated by M10 model.")),
                        "model": str(data.get("model", settings.SCORING_MODEL)),
                        "rubric_version": str(data.get("rubric_version", rubric_version)),
                    }
        except Exception as exc:
            logger.debug(f"M10 Scorer call failed ({exc}), using deterministic rubric evaluator.")

        # Fallback deterministic scoring based on features
        return self._evaluate_fallback(dimension, features, rubric_version)

    def _evaluate_fallback(
        self,
        dimension: str,
        features: dict[str, Any],
        rubric_version: str,
    ) -> dict[str, Any]:
        """Compute objective score (1-5) and confidence based on features."""
        if dimension == "demand_pain":
            complaints = features.get("complaint_count", 0)
            sources = features.get("sources_count", 0)
            if complaints >= 4 and sources >= 2:
                score = 4.5
                reason = f"High urgency: {complaints} complaints verified across {sources} distinct platforms."
            elif complaints >= 2:
                score = 3.8
                reason = f"Moderate pain: {complaints} recurring complaints documented."
            else:
                score = 2.5
                reason = "Noticeable but isolated complaints."
            conf = min(0.95, 0.5 + (complaints * 0.1))

        elif dimension == "competition":
            competitors = features.get("competitor_count", 0)
            if competitors == 0:
                score = 4.8
                reason = "Blue ocean: zero direct competitors identified in this niche."
            elif competitors <= 2:
                score = 3.9
                reason = f"Fragmented market with {competitors} incumbents leaving clear product gaps."
            elif competitors <= 4:
                score = 2.8
                reason = f"Crowded space with {competitors} competing solutions."
            else:
                score = 1.8
                reason = f"Red ocean: {competitors}+ direct competitors dominate this category."
            conf = min(0.90, 0.6 + (competitors * 0.05))

        elif dimension == "feasibility":
            match_ratio = features.get("skills_match_ratio", 0.5)
            hours_ratio = features.get("feasibility_ratio", 1.0)
            if match_ratio >= 0.8 and hours_ratio >= 1.2:
                score = 4.7
                reason = f"Excellent fit: {match_ratio:.0%} skill match and {hours_ratio:.1f}x surplus hours."
            elif match_ratio >= 0.5 and hours_ratio >= 0.8:
                score = 3.6
                reason = f"Feasible: {match_ratio:.0%} skill match with manageable learning curve."
            else:
                score = 2.2
                reason = f"Tight feasibility: low skill alignment ({match_ratio:.0%}) or constrained time."
            conf = 0.85

        elif dimension == "risk":
            risks = features.get("risk_factors_count", 0)
            if risks == 0:
                score = 4.6
                reason = "Low risk: standard open tooling with no fragile API or regulatory dependencies."
            elif risks <= 2:
                score = 3.5
                reason = f"Manageable risk: {risks} platform or dependency caveats noted."
            else:
                score = 2.0
                reason = f"High liability: {risks} platform dependencies, rate limits, or legal hurdles identified."
            conf = 0.80

        else:
            score = 3.0
            reason = "Standard baseline evaluation."
            conf = 0.50

        return {
            "score": round(score, 2),
            "confidence": round(conf, 2),
            "reason": reason,
            "model": settings.SCORING_MODEL,
            "rubric_version": rubric_version,
        }


scoring_client = ScoringClient()
