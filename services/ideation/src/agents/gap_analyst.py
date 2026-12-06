import logging
import time

from src.kb_client import evidence_id, kb_client
from src.schemas import IdeaItem
from src.tracer import tracer

logger = logging.getLogger("gap_analyst_agent")


class GapAnalystAgent:
    def __init__(self) -> None:
        self.agent_name = "gap_analyst"

    async def enrich_ideas(
        self,
        run_id: str,
        ideas: list[IdeaItem],
        round_number: int = 1,
    ) -> list[IdeaItem]:
        """
        Enrich each idea by searching KB for complaints and missing features,
        adding evidence_ids to each idea.
        """
        start_time = time.perf_counter()
        total_evidence_added = 0

        for idea in ideas:
            # Search KB for complaints and missing features
            query = f"{idea.title} {idea.description}"
            found = await kb_client.search_complaints(query=query, niche=idea.niche)

            known = set(idea.evidence_ids) | set(idea.gap_evidence_ids)
            new_ids = [i for i in dict.fromkeys(map(evidence_id, found)) if i not in known]
            idea.evidence_ids.extend(new_ids)
            total_evidence_added += len(new_ids)

        latency = round(time.perf_counter() - start_time, 3)
        cost = 0.0  # Search only, no model call

        # Trace agent call to M13
        await tracer.trace(
            run_id=run_id,
            agent_name=self.agent_name,
            input_summary=f"Enriching {len(ideas)} ideas with KB complaints & missing features (Round {round_number})",
            output_summary=f"Enriched {len(ideas)} ideas with {total_evidence_added} total evidence IDs",
            latency=latency,
            cost=cost,
            status="completed",
        )

        return ideas


gap_analyst_agent = GapAnalystAgent()
