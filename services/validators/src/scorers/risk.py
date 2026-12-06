import re
from typing import Any

from src.schemas import IdeaInput, ProfileInput
from src.scorers.base import ScorerAgent, common_features, count_matching

PLATFORM_TERMS = r"rate limit|api (access|pricing|change)|terms of service|deprecat|ban(ned)?\b|scrap"
LEGAL_TERMS = r"gdpr|hipaa|privacy|legal|lawsuit|copyright|medical|financial advice|security"
# The idea itself asks for something that must not be built.
BLOCKERS = [
    r"without (their |user )?(consent|permission|knowledge)",
    r"keylogger|spyware|stalkerware",
    r"bypass(es|ing)? (the )?(paywall|drm|authentication)",
    r"sell(s|ing)? (user|personal) data",
    r"fake reviews?",
    r"crack(s|ing)? passwords?",
]


def find_blocker(text: str) -> str | None:
    for pattern in BLOCKERS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    return None


class RiskScorer(ScorerAgent):
    name = "scorer_risk"
    dimensions = ("risk",)

    def query(self, idea: IdeaInput) -> str:
        return f"{idea.title} {idea.description} legal privacy security platform dependency"

    def features(
        self, idea: IdeaInput, profile: ProfileInput, evidence: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        text = f"{idea.title} {idea.description}"
        platform = count_matching(evidence, PLATFORM_TERMS)
        legal = count_matching(evidence, LEGAL_TERMS)
        own = sum(
            1 for p in (PLATFORM_TERMS, LEGAL_TERMS) if re.search(p, text, re.IGNORECASE)
        )
        return {
            "risk": common_features(evidence)
            | {
                "platform_dependency_count": platform,
                "legal_mention_count": legal,
                "risk_factors_count": platform + legal + own,
                "blocker": find_blocker(text),
            }
        }


risk_scorer = RiskScorer()
