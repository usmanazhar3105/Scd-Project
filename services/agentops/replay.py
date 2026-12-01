"""
Replay CLI: python replay.py {run_id}
Re-runs a stored run using the recorded tool outputs (no live calls).
"""

import argparse
import json
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))


def load_run_trace(run_id: str, traces_dir: Path) -> list[dict]:
    file_path = traces_dir / f"{run_id}.jsonl"
    if not file_path.exists():
        print(f"Error: Trace file not found at {file_path}", file=sys.stderr)
        sys.exit(1)

    records = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def replay_run(run_id: str, traces_dir: Path, speed_factor: float = 1.0) -> None:
    print(f"\n{'='*60}")
    print(f"  REPLAYING RUN: {run_id}")
    print(f"{'='*60}\n")

    records = load_run_trace(run_id, traces_dir)
    if not records:
        print("No trace steps found in file.")
        return

    print(f"Loaded {len(records)} trace records. Replaying simulated pipeline...\n")

    total_tokens = 0
    total_cost = 0.0

    for i, step in enumerate(records, 1):
        step_id = step.get("step_id", f"step-{i}")
        agent = step.get("agent", "unknown")
        kind = step.get("kind", "llm")
        tool = step.get("tool")
        latency = step.get("latency_ms", 0.0)
        cost = step.get("cost_usd", 0.0)
        tokens = step.get("tokens_in", 0) + step.get("tokens_out", 0)
        output = step.get("output")
        cache_hit = step.get("cache_hit", False)

        total_tokens += tokens
        total_cost += cost

        # Simulated sleep (scaled)
        sleep_time = min(latency / 1000.0 / speed_factor, 0.1)
        if sleep_time > 0:
            time.sleep(sleep_time)

        status_marker = "[CACHE]" if cache_hit else "[REPLAY]"
        tool_str = f"-> tool: {tool}" if tool else ""

        print(f"{i:02d}. {status_marker} Agent: {agent:15s} | Kind: {kind:6s} {tool_str}")
        print(f"    Step: {step_id} | Latency: {latency:.1f}ms | Cost: ${cost:.5f} | Tokens: {tokens}")
        if output:
            summary = str(output)[:120] + "..." if len(str(output)) > 120 else str(output)
            print(f"    Output (cached replay): {summary}")
        print("-" * 60)

    print("\n" + "=" * 60)
    print(f"  REPLAY COMPLETE: {len(records)} steps replayed without live calls.")
    print(f"  Total Tokens: {total_tokens} | Total Cost: ${total_cost:.5f}")
    print("=" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Replay an idea-validator run from recorded traces.")
    parser.add_argument("run_id", type=str, help="The run_id to replay")
    parser.add_argument(
        "--traces-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "traces",
        help="Directory where traces are stored",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=10.0,
        help="Speed multiplier for replay latency (default 10x)",
    )

    args = parser.parse_args()
    replay_run(args.run_id, args.traces_dir, args.speed)


if __name__ == "__main__":
    main()
