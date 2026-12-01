import logging
import uuid

from src.agents.gap_analyst import gap_analyst_agent
from src.agents.ideator import ideator_agent
from src.agents.skeptic import skeptic_agent
from src.config import settings
from src.kb_client import kb_client
from src.schemas import (
    GapInput,
    GenerateResponse,
    IdeaItem,
    ProfileInput,
)
from src.tracer import tracer

logger = logging.getLogger("debate_engine")


class DebateEngine:
    async def run_debate_loop(
        self,
        profile: ProfileInput,
        gaps: list[GapInput] | None = None,
        max_rounds: int = 3,
    ) -> GenerateResponse:
        """
        Execute iterative debate loop:
        Round: Ideator -> Gap Analyst -> Skeptic -> (repeat or stop)
        Ideas surviving all rounds are returned.
        Every agent call is traced to M13.
        """
        run_id = f"run_ideation_{uuid.uuid4().hex[:12]}"
        effective_max_rounds = min(max_rounds, settings.MAX_DEBATE_ROUNDS)

        # 1. Obtain market gaps from Analyst service if not supplied
        active_gaps = gaps or await kb_client.fetch_market_gaps()
        if not active_gaps:
            logger.warning("No market gaps available, using default gap.")
            active_gaps = [
                GapInput(
                    niche="devtools",
                    gap_description="General developer workflow bottlenecks and testing pain.",
                    supporting_card_ids=["card-dev-01", "card-dev-02"],
                )
            ]

        surviving_ideas: list[IdeaItem] = []
        all_evaluated_ideas: list[IdeaItem] = []
        rounds_completed = 0

        target_ideas = settings.IDEATOR_IDEAS_COUNT

        for current_round in range(1, effective_max_rounds + 1):
            rounds_completed += 1
            needed_ideas = target_ideas - len(surviving_ideas)
            if needed_ideas <= 0:
                logger.info(f"Target of {target_ideas} surviving ideas met before round {current_round}.")
                break

            logger.info(
                f"[Debate Loop] Round {current_round}/{effective_max_rounds}: "
                f"Generating {needed_ideas} candidate ideas..."
            )

            # Step A: Ideator Agent proposes ideas citing gap evidence
            round_candidates = await ideator_agent.propose_ideas(
                run_id=run_id,
                gaps=active_gaps,
                profile=profile,
                count=needed_ideas,
                round_number=current_round,
            )

            # Step B: Gap Analyst Agent enriches with KB complaints & missing features
            enriched_candidates = await gap_analyst_agent.enrich_ideas(
                run_id=run_id,
                ideas=round_candidates,
                round_number=current_round,
            )

            # Step C: Skeptic Agent challenges with counter-evidence
            evaluated_candidates = await skeptic_agent.evaluate_ideas(
                run_id=run_id,
                ideas=enriched_candidates,
                round_number=current_round,
            )

            all_evaluated_ideas.extend(evaluated_candidates)

            # Filter surviving ideas (those not eliminated by 2+ objections)
            round_survivors = [i for i in evaluated_candidates if i.survived]
            surviving_ideas.extend(round_survivors)

            logger.info(
                f"[Debate Loop] Round {current_round} complete: "
                f"{len(round_survivors)} survived, total surviving so far: {len(surviving_ideas)}"
            )

            # If all candidates in this round survived or we reached max rounds, exit loop
            if len(round_survivors) == len(round_candidates):
                break

        # Filter traces matching this run_id
        run_traces = [t for t in tracer.in_memory_traces if t.run_id == run_id]

        return GenerateResponse(
            status="completed",
            run_id=run_id,
            rounds_completed=rounds_completed,
            ideas=surviving_ideas if surviving_ideas else [i for i in all_evaluated_ideas if i.survived],
            total_surviving=len(surviving_ideas),
            traces=run_traces,
        )


debate_engine = DebateEngine()
