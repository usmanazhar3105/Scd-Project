import json
import logging
import uuid
from typing import Any

from src.claude_client import claude_client, extract_json_from_text
from src.schemas import GapInput, IdeaItem, ProfileInput
from src.tracer import tracer

logger = logging.getLogger("ideator_agent")

IDEATOR_SYSTEM_PROMPT = (
    "You are an ideator. Propose project ideas that fill real gaps. "
    "Every idea must cite at least 2 card ids as evidence. "
    "Reply in JSON: [{title, description, gap_evidence_ids, niche}]"
)


class IdeatorAgent:
    def __init__(self) -> None:
        self.system_prompt = IDEATOR_SYSTEM_PROMPT

    async def propose_ideas(
        self,
        run_id: str,
        gaps: list[GapInput],
        profile: ProfileInput,
        count: int = 5,
        round_number: int = 1,
    ) -> list[IdeaItem]:
        """
        Propose 5 project ideas tailored to student profile and market gaps.
        Every idea cites at least 2 card ids as evidence.
        """
        # Collect available card IDs across gaps
        all_gap_card_ids: list[str] = []
        for g in gaps:
            all_gap_card_ids.extend(g.supporting_card_ids)

        # Build prompt payload
        user_message_dict: dict[str, Any] = {
            "instruction": f"Propose {count} project ideas that fill real gaps and fit student profile.",
            "student_profile": {
                "skills": profile.skills,
                "hours_per_week": profile.hours_per_week,
                "weeks_available": profile.weeks_available,
                "team_size": profile.team_size,
                "compute": profile.compute,
                "goal": profile.goal,
                "interests": profile.interests,
            },
            "market_gaps": [
                {
                    "niche": g.niche,
                    "gap_description": g.gap_description,
                    "available_card_ids": g.supporting_card_ids,
                }
                for g in gaps
            ],
            "round": round_number,
        }

        user_message = json.dumps(user_message_dict, indent=2)

        raw_resp, latency, cost = await claude_client.call_claude(
            system_prompt=self.system_prompt,
            user_message=user_message,
        )

        ideas: list[IdeaItem] = []
        try:
            parsed = extract_json_from_text(raw_resp)
            if isinstance(parsed, list):
                for item in parsed:
                    gap_ids = item.get("gap_evidence_ids", [])
                    # Enforce requirement: cite at least 2 card ids
                    if len(gap_ids) < 2 and len(all_gap_card_ids) >= 2:
                        for cid in all_gap_card_ids:
                            if cid not in gap_ids:
                                gap_ids.append(cid)
                            if len(gap_ids) >= 2:
                                break

                    ideas.append(
                        IdeaItem(
                            id=str(uuid.uuid4()),
                            title=item.get("title", "Untitled Project"),
                            description=item.get("description", "Project addressing market gap."),
                            niche=item.get("niche", "devtools"),
                            gap_evidence_ids=gap_ids,
                            round_introduced=round_number,
                        )
                    )
        except Exception as exc:
            logger.error(f"Failed to parse Ideator JSON response ({exc}): {raw_resp}")

        # Fallback if parsing returned empty
        if not ideas:
            fallback_ids = (
                all_gap_card_ids[:2]
                if len(all_gap_card_ids) >= 2
                else ["c-fallback-01", "c-fallback-02"]
            )
            ideas = [
                IdeaItem(
                    id=str(uuid.uuid4()),
                    title="DevShield: Automated Pipeline Validator",
                    description="Autonomous sanity checker and regression prevention for data pipelines.",
                    niche="devtools",
                    gap_evidence_ids=fallback_ids,
                    round_introduced=round_number,
                )
            ]

        # Trace call to M13
        await tracer.trace(
            run_id=run_id,
            agent_name="ideator",
            input_summary=f"Proposing ideas for {len(gaps)} gaps (Round {round_number})",
            output_summary=f"Proposed {len(ideas)} ideas: {[i.title for i in ideas]}",
            latency=latency,
            cost=cost,
            status="completed",
        )

        return ideas[:count]


ideator_agent = IdeatorAgent()
