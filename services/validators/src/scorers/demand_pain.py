import time
from collections import Counter

from src.kb_client import kb_client
from src.schemas import DimensionScore, IdeaInput, ProfileInput
from src.scoring_client import scoring_client
from src.tracer import tracer


class DemandPainScorer:
    def __init__(self) -> None:
        self.dimension = "demand_pain"

    async def score(
        self,
        idea: IdeaInput,
        profile: ProfileInput,
        run_id: str,
    ) -> DimensionScore:
        """
        Score demand and pain points:
        1. Searches KB (POST /search) for problem complaints.
        2. Computes features from evidence (counts, dates, diversity).
        3. Calls POST /score on M10 with rubric + idea + evidence.
        4. If no evidence_ids returned: score = null, scorer abstains.
        """
        start_time = time.perf_counter()

        # 1. Search KB for problem complaints
        query = f"{idea.title} {idea.description} problem pain slow broken frustration manual"
        evidence_items = await kb_client.search(
            query=query,
            niche=idea.niche,
            top_k=8,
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
                reason="Abstaining: No relevant problem/complaint evidence found in KB.",
            )
            await tracer.trace(
                run_id=run_id,
                agent_name="scorer_demand_pain",
                input_summary=f"Demand pain search for '{idea.title}'",
                output_summary="Abstained: 0 evidence items found",
                latency=latency,
                cost=0.0002,
                status="abstained",
            )
            return dim_score

        # 2. Compute features from evidence (counts, dates, diversity)
        sources = [e.get("source", "unknown") for e in evidence_items]
        source_counts = Counter(sources)
        diversity_score = round(len(source_counts) / max(1, len(sources)), 2)

        features = {
            "complaint_count": len(evidence_items),
            "sources_count": len(source_counts),
            "source_distribution": dict(source_counts),
            "diversity_score": diversity_score,
            "sample_quotes": [e.get("quote", "")[:100] for e in evidence_items[:2]],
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
            agent_name="scorer_demand_pain",
            input_summary=f"Demand pain search for '{idea.title}' in niche '{idea.niche}'",
            output_summary=f"Score: {dim_score.score}, Conf: {dim_score.confidence}, Evidence: {len(evidence_ids)} cards",
            latency=latency,
            cost=cost,
            status="completed",
        )

        return dim_score


demand_pain_scorer = DemandPainScorer()
