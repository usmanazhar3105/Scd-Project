import time

from src.kb_client import kb_client
from src.schemas import DimensionScore, IdeaInput, ProfileInput
from src.scoring_client import scoring_client
from src.tracer import tracer


class FeasibilityScorer:
    def __init__(self) -> None:
        self.dimension = "feasibility"

    async def score(
        self,
        idea: IdeaInput,
        profile: ProfileInput,
        run_id: str,
    ) -> DimensionScore:
        """
        Score technical feasibility:
        1. Searches KB (POST /search) for tech architecture, libraries, implementation complexity.
        2. Computes features taking student hours/skills, estimates build effort.
        3. Calls POST /score on M10 with rubric + idea + evidence.
        4. If no evidence_ids returned: score = null, scorer abstains.
        """
        start_time = time.perf_counter()

        # 1. Search KB for implementation complexity, tech stack references, libraries
        query = f"{idea.niche} {idea.title} architecture framework sdk implementation tutorial"
        evidence_items = await kb_client.search(
            query=query,
            niche=idea.niche,
            top_k=6,
        )

        evidence_ids = [
            e["card_id"] for e in evidence_items if "card_id" in e and e["card_id"]
        ]

        # 5. Abstention rule: if no evidence_ids returned, score = null
        if not evidence_ids:
            latency = round(time.perf_counter() - start_time, 3)
            dim_score = DimensionScore(
                dimension=self.dimension,
                score=None,
                confidence=0.0,
                evidence_ids=[],
                features={},
                reason="Abstaining: No technical feasibility evidence found in KB.",
            )
            await tracer.trace(
                run_id=run_id,
                agent_name="scorer_feasibility",
                input_summary=f"Feasibility evaluation for '{idea.title}'",
                output_summary="Abstained: 0 evidence items found",
                latency=latency,
                cost=0.0002,
                status="abstained",
            )
            return dim_score

        # 2. Computes features from student hours and skills
        student_skills = {s.strip().lower() for s in profile.skills}
        idea_tokens = {w.lower() for w in f"{idea.title} {idea.description} {idea.niche}".split()}
        # Common dev keywords
        tech_keywords = {"python", "react", "typescript", "postgres", "sql", "fastapi", "docker", "ai", "llm", "node"}
        relevant_tech = (tech_keywords & idea_tokens) or {"python", "postgres"}
        matched_skills = student_skills & relevant_tech
        skills_match_ratio = round(len(matched_skills) / max(1, len(relevant_tech)), 2)

        hours_total = profile.hours_per_week * profile.weeks_available * profile.team_size
        # Baseline MVP effort estimate
        estimated_effort_hours = 120.0
        feasibility_ratio = round(hours_total / estimated_effort_hours, 2)

        features = {
            "skills_match_ratio": skills_match_ratio,
            "matched_skills": list(matched_skills),
            "hours_available_total": hours_total,
            "estimated_effort_hours": estimated_effort_hours,
            "feasibility_ratio": feasibility_ratio,
            "compute_tier": profile.compute,
            "goal": profile.goal,
            "evidence_count": len(evidence_items),
        }

        # 3. Call M10 scoring model
        scoring_res = await scoring_client.call_scorer(
            dimension=self.dimension,
            idea=idea.model_dump(),
            evidence=evidence_items,
            features=features,
        )

        latency = round(time.perf_counter() - start_time, 3)
        cost = 0.001

        dim_score = DimensionScore(
            dimension=self.dimension,
            score=scoring_res["score"],
            confidence=scoring_res["confidence"],
            evidence_ids=evidence_ids,
            features=features,
            reason=scoring_res["reason"],
            rubric_version=scoring_res["rubric_version"],
            model=scoring_res["model"],
        )

        # 4. Trace call
        await tracer.trace(
            run_id=run_id,
            agent_name="scorer_feasibility",
            input_summary=f"Feasibility scoring for '{idea.title}' (Skills: {profile.skills}, Hours: {hours_total}h)",
            output_summary=f"Score: {dim_score.score}, Conf: {dim_score.confidence}, Match: {skills_match_ratio:.0%}",
            latency=latency,
            cost=cost,
            status="completed",
        )

        return dim_score


feasibility_scorer = FeasibilityScorer()
