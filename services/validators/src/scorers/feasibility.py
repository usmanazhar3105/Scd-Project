"""
Feasibility agent. It scores fit for this student, and the learning value,
because both compare the idea with the student's skills.
"""

import re
from typing import Any

from src.schemas import IdeaInput, ProfileInput
from src.scorers.base import ScorerAgent, common_features

BASE_EFFORT_HOURS = 80
# Extra build hours when the description needs this kind of work.
EFFORT_EXTRAS = {
    r"fine.?tun|train(ing)? (a )?model|machine learning": 80,
    r"mobile|android|\bios\b": 60,
    r"real.?time|streaming|websocket": 40,
    r"payment|billing|checkout": 40,
    r"marketplace|two.sided": 60,
    r"hardware|\biot\b|sensor|robot": 120,
    r"blockchain|smart contract": 80,
    r"compiler|kernel|database engine|operating system": 200,
    r"social network": 80,
}
TECH_WORDS = [
    "python", "react", "typescript", "javascript", "node", "postgres", "sql", "fastapi",
    "docker", "kubernetes", "llm", "ai", "ml", "mobile", "rust", "go", "java", "redis",
    "vector", "websocket", "blockchain", "devops",
]


def tech_in(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9+#]+", text.lower()))
    return {t for t in TECH_WORDS if t in words}


def estimate_effort_hours(text: str) -> int:
    """A rough estimate from the kind of work that the description asks for."""
    extra = sum(
        hours
        for pattern, hours in EFFORT_EXTRAS.items()
        if re.search(pattern, text, re.IGNORECASE)
    )
    return BASE_EFFORT_HOURS + extra


class FeasibilityScorer(ScorerAgent):
    name = "scorer_feasibility"
    dimensions = ("feasibility", "learning")
    top_k = 6

    def query(self, idea: IdeaInput) -> str:
        return f"{idea.title} {idea.description} architecture framework sdk implementation"

    def features(
        self, idea: IdeaInput, profile: ProfileInput, evidence: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        text = f"{idea.title} {idea.description} {idea.niche or ''}"
        skills = {s.strip().lower() for s in profile.skills}
        needed = tech_in(text)
        matched = skills & needed
        # With no technology named, count any skill as a partial match.
        match_ratio = len(matched) / len(needed) if needed else (0.5 if skills else 0.0)

        available = profile.hours_per_week * profile.weeks_available * profile.team_size
        effort = estimate_effort_hours(text)
        interests = [i for i in profile.interests if i.strip().lower() in text.lower()]

        feasibility = common_features(evidence) | {
            "estimated_effort_hours": effort,
            "hours_available_total": available,
            "feasibility_ratio": round(available / effort, 2),
            "skills_match_ratio": round(match_ratio, 2),
            "matched_skills": sorted(matched),
            "compute_tier": profile.compute,
        }
        learning = common_features(evidence) | {
            "new_skills": sorted(needed - skills),
            "interest_matches": interests,
            "goal": profile.goal,
        }
        return {"feasibility": feasibility, "learning": learning}


feasibility_scorer = FeasibilityScorer()
