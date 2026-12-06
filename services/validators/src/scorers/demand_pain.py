from typing import Any

from src.schemas import IdeaInput, ProfileInput
from src.scorers.base import ScorerAgent, common_features, count_matching

COMPLAINTS = (
    r"problem|pain|slow|broken|frustrat|struggl|manual|annoying|wish|lack|fail|"
    r"hate|difficult|tedious|waste"
)


class DemandPainScorer(ScorerAgent):
    name = "scorer_demand_pain"
    dimensions = ("demand_pain",)

    def query(self, idea: IdeaInput) -> str:
        return f"{idea.title} {idea.description} problem pain slow broken frustration manual"

    def features(
        self, idea: IdeaInput, profile: ProfileInput, evidence: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        return {
            "demand_pain": common_features(evidence)
            | {"complaint_count": count_matching(evidence, COMPLAINTS)}
        }


demand_pain_scorer = DemandPainScorer()
