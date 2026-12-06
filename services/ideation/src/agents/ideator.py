import json
import logging
import uuid
from typing import Any

from src.claude_client import claude_client, extract_json_from_text
from src.errors import UpstreamError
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
        # A short list per gap keeps the prompt small. Only these ids may be cited.
        offered = {g.niche: g.supporting_card_ids[:10] for g in gaps}
        known_ids = {cid for ids in offered.values() for cid in ids}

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
                    "available_card_ids": offered[g.niche],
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

        try:
            parsed = extract_json_from_text(raw_resp)
            items = [item for item in parsed if isinstance(item, dict)]
        except (ValueError, TypeError) as exc:
            raise UpstreamError(f"The ideator did not reply with a JSON list: {exc}") from exc

        ideas: list[IdeaItem] = []
        for item in items:
            cited = [i for i in dict.fromkeys(item.get("gap_evidence_ids", [])) if i in known_ids]
            # An idea must cite at least 2 of the offered cards. Otherwise it is dropped.
            if len(cited) < 2 or not item.get("title") or not item.get("description"):
                logger.warning("Dropped an idea without two real citations: %s", item.get("title"))
                continue
            ideas.append(
                IdeaItem(
                    id=str(uuid.uuid4()),
                    title=item["title"],
                    description=item["description"],
                    niche=item.get("niche") or gaps[0].niche,
                    gap_evidence_ids=cited,
                    round_introduced=round_number,
                )
            )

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
