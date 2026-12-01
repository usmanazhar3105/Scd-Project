import json
import logging
from typing import Any

from src.claude_client import claude_client, extract_json_from_text
from src.kb_client import kb_client
from src.schemas import IdeaItem, ObjectionItem
from src.tracer import tracer

logger = logging.getLogger("skeptic_agent")

SKEPTIC_SYSTEM_PROMPT = (
    "You are a skeptic. Review the proposed project idea against the retrieved market counter-evidence "
    "and argue against it with strong, concrete objections. "
    "Every objection must cite evidence_ids. "
    "Reply in JSON: {\"objections\": [{\"objection\": str, \"evidence_ids\": [str]}]}"
)


class SkepticAgent:
    def __init__(self) -> None:
        self.agent_name = "skeptic"
        self.system_prompt = SKEPTIC_SYSTEM_PROMPT

    async def evaluate_ideas(
        self,
        run_id: str,
        ideas: list[IdeaItem],
        round_number: int = 1,
    ) -> list[IdeaItem]:
        """
        For each idea, searches KB for counter-evidence, calls Claude to argue against it,
        returns objections with evidence_ids. Ideas with 2+ evidence-backed objections
        are marked for removal.
        """
        total_latency = 0.0
        total_cost = 0.0
        eliminated_count = 0

        for idea in ideas:
            # 1. Search KB for counter-evidence
            counter_ids = await kb_client.search_counter_evidence(
                title=idea.title,
                niche=idea.niche,
            )

            # 2. Call Claude to argue against the idea
            user_payload: dict[str, Any] = {
                "idea_title": idea.title,
                "idea_description": idea.description,
                "niche": idea.niche,
                "counter_evidence_card_ids": counter_ids,
            }

            raw_resp, latency, cost = await claude_client.call_claude(
                system_prompt=self.system_prompt,
                user_message=json.dumps(user_payload, indent=2),
            )
            total_latency += latency
            total_cost += cost

            # 3. Parse objections
            objections: list[ObjectionItem] = []
            try:
                parsed = extract_json_from_text(raw_resp)
                raw_objs = parsed.get("objections", []) if isinstance(parsed, dict) else []
                for obj in raw_objs:
                    ev_ids = obj.get("evidence_ids", [])
                    # Ensure evidence_ids are present
                    if not ev_ids and counter_ids:
                        ev_ids = [counter_ids[0]]
                    objections.append(
                        ObjectionItem(
                            objection=obj.get("objection", "Significant incumbent competition."),
                            evidence_ids=ev_ids,
                        )
                    )
            except Exception as exc:
                logger.warning(f"Could not parse Skeptic response for '{idea.title}': {exc}")
                # Fallback single objection
                if counter_ids:
                    objections = [
                        ObjectionItem(
                            objection="Market incumbent dominates this category.",
                            evidence_ids=[counter_ids[0]],
                        )
                    ]

            idea.objections = objections

            # 4. Removal Rule: Ideas with 2+ evidence-backed objections are marked for removal
            evidence_backed_objections = [
                obj for obj in objections if len(obj.evidence_ids) > 0
            ]

            if len(evidence_backed_objections) >= 2:
                idea.survived = False
                idea.elimination_reason = (
                    f"Marked for removal: {len(evidence_backed_objections)} evidence-backed objections raised by Skeptic."
                )
                eliminated_count += 1
            else:
                idea.survived = True
                idea.elimination_reason = None

        # 5. Trace Skeptic call to M13
        await tracer.trace(
            run_id=run_id,
            agent_name=self.agent_name,
            input_summary=f"Skeptic challenged {len(ideas)} ideas (Round {round_number})",
            output_summary=f"Evaluated {len(ideas)} ideas: {eliminated_count} marked for removal, {len(ideas) - eliminated_count} survived",
            latency=round(total_latency, 3),
            cost=round(total_cost, 6),
            status="completed",
        )

        return ideas


skeptic_agent = SkepticAgent()
