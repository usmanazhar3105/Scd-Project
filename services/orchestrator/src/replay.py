"""Re-run a stored run with its recorded results: python -m src.replay RUN_ID"""

import asyncio
import json
import sys
import uuid

from src.schemas import RunState
from src.state_machine import get_run
from src.workflows import run_validate_workflow


async def replay_run(original: RunState) -> dict:
    """Use the recorded tool and model results, compute the verdict again, and compare."""
    copy = original.model_copy(
        deep=True,
        update={
            "run_id": f"replay-{uuid.uuid4().hex[:12]}",
            "status": "queued",
            "replay": True,
            "interactive": False,
            "verdict": None,
            "error": None,
            "history": [],
            "events": [],
            "current_cost_usd": 0.0,
        },
    )
    copy.step_cache.pop("verdict", None)
    result = await run_validate_workflow(copy)

    def outcome(state: RunState) -> dict:
        return {k: (state.verdict or {}).get(k) for k in ("verdict", "score", "gates")}

    return {
        "run_id": original.run_id,
        "replay_run_id": result.run_id,
        "status": result.status,
        "error": result.error,
        "recorded": outcome(original),
        "replayed": outcome(result),
        "same": result.status == "completed" and outcome(original) == outcome(result),
    }


async def main(run_id: str) -> int:
    original = await get_run(run_id)
    if not original or original.kind != "validate":
        print(f"No stored validate run {run_id}.")
        return 2
    report = await replay_run(original)
    print(json.dumps(report, indent=2))
    return 0 if report["same"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
