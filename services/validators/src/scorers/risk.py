import time
from collections import Counter

from src.kb_client import kb_client
from src.schemas import DimensionScore, IdeaInput, ProfileInput
from src.scoring_client import scoring_client
from src.tracer import tracer


class RiskScorer:
    def __init__(self) -> None:
        self.dimension = "risk"

    async def score(
        self,
        idea: IdeaInput,
        profile: ProfileInput,
        run_id: str,
    ) -> DimensionScore:
        """
        Score legal, privacy, and platform dependency risks:
        1. Searches KB (POST /search) for legal/privacy/platform-dependency mentions.
        2. Computes features from evidence (counts, dates, diversity).
        3. Calls POST /score on M10 with rubric + idea + evidence.
        4. If no evidence_ids returned: score = null, scorer abstains.
        """
        start_time = time.perf_counter()

        # 1. Search KB for risk, compliance, rate limits, scraping bans, API terms
        query = f"{idea.niche} {idea.title} api terms rate limit privacy gdpr legal security dependency ban"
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
                reason="Abstaining: No risk or compliance evidence found in KB.",
            )
            await tracer.trace(
                run_id=run_id,
                agent_name="scorer_risk",
                input_summary=f"Risk evaluation for '{idea.title}'",
                output_summary="Abstained: 0 evidence items found",
                latency=latency,
                cost=0.0002,
                status="abstained",
            )
            return dim_score

        # 2. Compute features from evidence
        sources = [e.get("source", "unknown") for e in evidence_items]
        source_counts = Counter(sources)

        # Count occurrences of risk keywords in evidence quotes
        quotes_corpus = " ".join(e.get("quote", "").lower() for e in evidence_items)
        platform_mentions = quotes_corpus.count("api") + quotes_corpus.count("rate limit")
        compliance_mentions = quotes_corpus.count("privacy") + quotes_corpus.count("gdpr") + quotes_corpus.count("legal")

        features = {
            "risk_factors_count": len(evidence_items),
            "platform_dependency_count": platform_mentions,
            "compliance_mentions": compliance_mentions,
            "sources_count": len(source_counts),
            "source_distribution": dict(source_counts),
            "sample_risk_quotes": [e.get("quote", "")[:100] for e in evidence_items[:2]],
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
            agent_name="scorer_risk",
            input_summary=f"Risk scoring for '{idea.title}'",
            output_summary=f"Score: {dim_score.score}, Conf: {dim_score.confidence}, Risks: {len(evidence_ids)} factors",
            latency=latency,
            cost=cost,
            status="completed",
        )

        return dim_score


risk_scorer = RiskScorer()
