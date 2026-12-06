"""
The Validate and Discover workflows.

A run stops at three points and waits: a clarifying question, an approval for
expensive work, or the end. It resumes with the same state, and a step whose
input did not change is not run again.
"""

import asyncio
import logging
from typing import Any

from src import clients
from src.config import settings
from src.schemas import Idea, RunState
from src.state_machine import (
    decision,
    emit_event,
    execute_step,
    save_run,
    set_status,
)

logger = logging.getLogger("orchestrator_workflows")

DEEP_SOURCES = ("hackernews", "github", "reddit")
VERDICT_ORDER = {"GO": 0, "PIVOT": 1, "INSUFFICIENT_EVIDENCE": 2, "NO-GO": 3}
MODEL_FREE_PREFIX = "rules"


def deep_search_cost() -> float:
    pages = settings.DEEP_SEARCH_ITEMS_PER_SOURCE * len(DEEP_SOURCES)
    return round(
        pages * settings.COST_PER_PAGE_USD + 6 * settings.COST_PER_MODEL_CALL_USD, 4
    )


async def _fail(state: RunState, message: str) -> RunState:
    state.error = message
    await set_status(state, "failed")
    await emit_event(state, "workflow_failed", {"error": message})
    return state


async def _complete(state: RunState) -> RunState:
    await set_status(state, "completed")
    await emit_event(
        state,
        "workflow_completed",
        {"verdict": state.verdict, "ranked_ideas": state.ranked_ideas},
    )
    return state


async def _relay_traces(state: RunState) -> None:
    """Show the scorer agents' tool calls while the scoring step runs."""
    seen: set[str] = set()
    while True:
        await asyncio.sleep(1.0)
        try:
            records = await clients.read_trace(state.run_id)
        except Exception:
            continue
        for record in records:
            key = f"{record.get('agent')}:{record.get('tool')}"
            if record.get("agent") != "orchestrator" and key not in seen:
                seen.add(key)
                await emit_event(
                    state,
                    "tool_call",
                    {"agent": record.get("agent"), "tool": record.get("tool")},
                )


async def _score_and_judge(state: RunState) -> None:
    assert state.idea is not None
    idea, profile = state.idea.model_dump(), state.profile.model_dump()

    relay = asyncio.create_task(_relay_traces(state))
    try:
        scored = await execute_step(
            state,
            "score",
            "validators",
            "score_idea",
            {"idea": idea, "profile": profile},
            lambda: clients.score_idea(idea, profile, state.run_id),
            estimated_cost=6 * settings.COST_PER_MODEL_CALL_USD,
            timeout=settings.SCORING_TIMEOUT_SECONDS,
        )
    finally:
        relay.cancel()
    state.scores, state.evidence = scored["scores"], scored["evidence"]
    await judge(state)


def verdict_payload(state: RunState) -> dict[str, Any]:
    return {
        "idea_id": state.run_id,
        "version": state.version,
        "run_id": state.run_id,
        "scores": state.scores,
        "evidence": state.evidence,
        "objections": state.objections,
        "profile": state.profile.model_dump(),
    }


async def judge(state: RunState) -> None:
    payload = verdict_payload(state)
    state.verdict = await execute_step(
        state, "verdict", "verdict", "compute_verdict", payload,
        lambda: clients.verdict(payload),
    )
    await decision(
        state,
        "verdict_computed",
        {k: state.verdict.get(k) for k in ("verdict", "score", "gates", "stability")},
    )


async def _check_claims(state: RunState) -> None:
    """Ask the critic about each reason that a model wrote."""
    claims, checks = [], []
    for score in state.scores:
        if score.get("score") is None:
            continue
        if str(score.get("model", "")).startswith(MODEL_FREE_PREFIX):
            checks.append(
                {
                    "dimension": score["dimension"],
                    "claim": score["reason"],
                    "supported": None,
                    "reason": "Computed from evidence features. No model claim to check.",
                }
            )
            continue
        claims.append((score["dimension"], {"text": score["reason"], "evidence_ids": score["evidence_ids"]}))

    if claims:
        payload = [claim for _, claim in claims]

        async def call() -> dict:
            return {"results": await clients.check_claims(payload)}

        result = await execute_step(
            state, "check", "critic", "check_claims", payload, call,
            timeout=settings.SCORING_TIMEOUT_SECONDS,
        )
        checks.extend(
            {"dimension": dimension, **answer}
            for (dimension, _), answer in zip(claims, result["results"], strict=True)
        )
    state.claim_checks = checks


async def _run_deep_search(state: RunState) -> None:
    assert state.idea is not None
    query = f"{state.idea.title} {state.idea.niche or ''}".strip()
    items: list[dict] = []
    errors: list[str] = []
    answers = await asyncio.gather(
        *(clients.scout(s, query, settings.DEEP_SEARCH_ITEMS_PER_SOURCE) for s in DEEP_SOURCES),
        return_exceptions=True,
    )
    for source, answer in zip(DEEP_SOURCES, answers, strict=True):
        if isinstance(answer, BaseException):
            errors.append(f"{source}: {answer}")
        else:
            items.extend(answer)

    added = (await clients.ingest(items))["added"] if items else 0
    state.current_cost_usd += len(items) * settings.COST_PER_PAGE_USD
    state.deep_search = "done"
    # New cards can change the scores, so score again.
    state.step_cache.pop("score", None)
    await decision(
        state, "deep_search_done", {"items": len(items), "added": added, "failed_sources": errors}
    )


def _question_for(state: RunState) -> str:
    missing = " ".join((state.verdict or {}).get("missing", []))
    return (
        "There is too little evidence to give a verdict. Who is the target user, "
        f"and what problem do they have today? ({missing})"
    )


async def run_validate_workflow(state: RunState) -> RunState:
    """Run or resume a Validate run until it completes, fails or must wait."""
    await set_status(state, "running")
    await emit_event(state, "workflow_started", {"kind": "validate"})
    try:
        assert state.idea is not None
        text = f"{state.idea.title}\n{state.idea.description}"

        async def screen() -> dict:
            await clients.screen_input(text)
            return {"ok": True}

        await execute_step(state, "intake", "critic", "screen_input", text, screen)

        if state.deep_search == "approved":
            await _run_deep_search(state)

        await _score_and_judge(state)
        assert state.verdict is not None

        insufficient = state.verdict["verdict"] == "INSUFFICIENT_EVIDENCE"
        if insufficient and state.interactive:
            short = len(state.idea.description.split()) < settings.SHORT_DESCRIPTION_WORDS
            # Ask only when the answer can change the result.
            if short and not state.clarified:
                state.question = _question_for(state)
                await set_status(state, "waiting_clarification")
                await decision(state, "clarification_needed", {"question": state.question})
                return state

            if state.deep_search == "not_offered":
                cost = deep_search_cost()
                if await clients.approval_required(state.current_cost_usd + cost):
                    state.approval = {
                        "action": "deep_search",
                        "estimated_cost_usd": cost,
                        "spent_usd": round(state.current_cost_usd, 6),
                        "reason": "Search the sources for new evidence about this idea, then score it again.",
                    }
                    await set_status(state, "waiting_approval")
                    await decision(state, "approval_required", state.approval)
                    return state
                await _run_deep_search(state)
                await _score_and_judge(state)

        await _check_claims(state)
        return await _complete(state)
    except Exception as exc:
        logger.exception("Run %s failed", state.run_id)
        return await _fail(state, str(exc))


async def run_discover_workflow(state: RunState) -> RunState:
    await set_status(state, "running")
    await emit_event(state, "workflow_started", {"kind": "discover"})
    try:

        async def find_gaps() -> dict:
            return {"gaps": await clients.gaps()}

        found = (
            await execute_step(
                state, "gaps", "analyst", "get_gaps", None, find_gaps,
                timeout=settings.DISCOVER_TIMEOUT_SECONDS,
            )
        )["gaps"]
        if not found:
            return await _fail(
                state,
                "The analyst found no market gaps. Load cards into the knowledge base first.",
            )

        wish = (state.niche_wish or "").lower()
        matching = [
            g for g in found
            if wish and wish in f"{g.get('niche', '')} {g.get('gap_description', '')}".lower()
        ]
        if wish and not matching:
            await decision(state, "niche_not_found", {"niche_wish": state.niche_wish})
        chosen = (matching or found)[:5]

        profile = state.profile.model_dump()
        generated = await execute_step(
            state, "ideation", "ideation", "generate_ideas",
            {"gaps": chosen, "profile": profile},
            lambda: clients.generate_ideas(chosen, profile),
            timeout=settings.DISCOVER_TIMEOUT_SECONDS,
        )
        survivors = [i for i in generated["ideas"] if i.get("survived", True)]

        limit = asyncio.Semaphore(3)

        async def validate_one(number: int, idea: dict) -> RunState:
            sub = RunState(
                run_id=f"{state.run_id}-{number}",
                kind="validate",
                interactive=False,
                profile=state.profile,
                idea=Idea(
                    title=idea["title"],
                    description=idea["description"],
                    niche=idea.get("niche"),
                    gap_evidence_ids=idea.get("gap_evidence_ids", []),
                ),
            )
            await save_run(sub)
            async with limit:
                return await run_validate_workflow(sub)

        results = await asyncio.gather(
            *(
                validate_one(n, idea)
                for n, idea in enumerate(survivors[: settings.MAX_DISCOVER_IDEAS], start=1)
            )
        )
        state.current_cost_usd += sum(r.current_cost_usd for r in results)

        cards = [
            {
                "run_id": r.run_id,
                "idea": r.idea.model_dump(),
                "verdict": r.verdict["verdict"],
                "score": r.verdict["score"],
                "reason": r.verdict["reason"],
            }
            for r in results
            if r.status == "completed" and r.idea and r.verdict
        ]
        if results and not cards:
            return await _fail(state, f"No idea could be validated: {results[0].error}")
        cards.sort(key=lambda c: (VERDICT_ORDER.get(c["verdict"], 9), -c["score"]))
        state.ranked_ideas = cards
        return await _complete(state)
    except Exception as exc:
        logger.exception("Run %s failed", state.run_id)
        return await _fail(state, str(exc))


async def challenge(state: RunState, dimension: str) -> dict[str, Any]:
    """The skeptic objects to one claim. An accepted objection changes the verdict."""
    score = next(
        (s for s in state.scores if s["dimension"] == dimension and s.get("score") is not None),
        None,
    )
    if score is None:
        raise ValueError(f"There is no scored claim for {dimension}.")

    assert state.idea is not None
    idea = f"{state.idea.title}. {state.idea.description}"
    answer = await clients.challenge_claim(score["reason"], score["evidence_ids"], idea)
    outcome = {
        "dimension": dimension,
        "upheld": bool(answer["upheld"]),
        "objection": answer["objection"],
        "version": state.version,
    }
    if outcome["upheld"]:
        state.objections.append(
            {
                "dimension": dimension,
                "accepted": True,
                "text": answer["objection"],
                "evidence_ids": answer["evidence_ids"],
            }
        )
        state.version += 1
        outcome["version"] = state.version
        await judge(state)
    await decision(state, "claim_challenged", outcome)
    await save_run(state)
    return outcome


async def what_if(state: RunState, changes: dict[str, float]) -> dict[str, Any]:
    """Ask the engine what new scores would give. The run does not change."""
    payload = verdict_payload(state) | {"changes": changes, "version": state.version + 1}
    result = await clients.verdict(payload, what_if=True)
    await decision(state, "what_if", {"changes": changes, "verdict": result["verdict"]})
    return result
