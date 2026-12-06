"""Competition and Differentiation agent."""

import re
from typing import Any

from src.schemas import IdeaInput, ProfileInput
from src.scorers.base import (
    ScorerAgent,
    common_features,
    count_matching,
    significant_words,
)

PRODUCT_SOURCES = {"github", "producthunt"}
LAUNCH_WORDS = re.compile(r"show hn|launch|introducing|we built|i built", re.IGNORECASE)
GAP_WORDS = r"missing|lacks?\b|no way|wish|does ?n[o']t|without|can ?n[o']t|only supports"
DUPLICATE_OVERLAP = 0.7


def _is_product(item: dict[str, Any]) -> bool:
    text = f"{item.get('title') or ''} {item.get('quote', '')}"
    return item.get("source") in PRODUCT_SOURCES or bool(LAUNCH_WORDS.search(text))


class CompetitionScorer(ScorerAgent):
    name = "scorer_competition"
    dimensions = ("competition", "differentiation")

    def query(self, idea: IdeaInput) -> str:
        return f"{idea.title} {idea.description} alternative competitor existing product"

    def features(
        self, idea: IdeaInput, profile: ProfileInput, evidence: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        wanted = significant_words(f"{idea.title} {idea.description}")
        products = {
            e.get("url") or e.get("card_id"): e for e in evidence if _is_product(e)
        }

        max_overlap, closest = 0.0, None
        for item in products.values():
            words = significant_words(f"{item.get('title') or ''} {item.get('quote', '')}")
            overlap = len(wanted & words) / len(wanted) if wanted else 0.0
            if overlap > max_overlap:
                max_overlap, closest = overlap, item

        duplicate = None
        # A very short description matches too much to call anything a duplicate.
        if closest and max_overlap >= DUPLICATE_OVERLAP and len(wanted) >= 5:
            duplicate = closest.get("title") or closest.get("url")

        competition = common_features(evidence) | {
            "competitor_count": len(products),
            "duplicate_product": duplicate,
        }
        differentiation = common_features(evidence) | {
            "max_overlap": round(max_overlap, 2),
            "gap_mentions": count_matching(evidence, GAP_WORDS),
        }
        return {"competition": competition, "differentiation": differentiation}


competition_scorer = CompetitionScorer()
