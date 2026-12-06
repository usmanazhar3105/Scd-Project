"""Build the scorer dataset from real scoring requests.

1. Draft. Start the system with the hosted model and SCORER_CAPTURE_PATH set on the scorer.
   Each valid scoring call is then stored with its exact prompt and a draft label.
       python prepare_data.py draft --ideas 60
2. Check at least 60 lines by hand. Fix the label in the "assistant" message and set
   "checked": true. Do this yourself: these lines are the test set.
3. Split by idea.
       python prepare_data.py split
"""

import argparse
import hashlib
import json
import random
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
CAPTURE_PATH = DATA_DIR / "draft.jsonl"
SNAPSHOT_PATH = ROOT / "jobs" / "ingestion" / "data" / "snapshot.jsonl"
LABELLED_SET_PATH = ROOT / "eval" / "labelled_set.json"


def idea_of(example: dict) -> str:
    """The idea section of the user prompt (see build_user_prompt in the scorer)."""
    user = next(m["content"] for m in example["messages"] if m["role"] == "user")
    return user.split("\n\nFEATURES:")[0].removeprefix("IDEA:\n").strip()


def split(examples: list[dict], reserved_titles: list[str], seed: int = 42):
    """Split by idea. Test holds only hand-checked lines. Evaluation ideas are left out."""
    by_idea: dict[str, list[dict]] = {}
    for example in examples:
        text = idea_of(example)
        if any(title.lower() in text.lower() for title in reserved_titles):
            continue
        by_idea.setdefault(hashlib.sha1(text.encode()).hexdigest(), []).append(example)

    checked = [k for k, rows in by_idea.items() if any(r.get("checked") for r in rows)]
    random.Random(seed).shuffle(checked)
    # About a fifth of all ideas, taken from those that have checked lines.
    test_ideas = set(checked[: max(1, round(len(by_idea) * 0.2))] if checked else [])

    test = [r for k in test_ideas for r in by_idea[k] if r.get("checked")]
    train = [r for k, rows in by_idea.items() if k not in test_ideas for r in rows]
    return train, test


def draft(ideas: int, validators_url: str) -> None:
    items = [json.loads(line) for line in SNAPSHOT_PATH.read_text(encoding="utf-8").splitlines()]
    random.Random(7).shuffle(items)
    for number, item in enumerate(items[:ideas], 1):
        body = {
            "idea": {"title": item["title"][:255], "description": item["raw_text"][:600] or item["title"]},
            "profile": {"skills": ["python"], "hours_per_week": 15, "goal": "startup"},
            "run_id": f"draft-{number}",
        }
        request = urllib.request.Request(
            f"{validators_url}/score-idea",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=300):
                print(f"{number}/{ideas} scored")
        except OSError as exc:
            print(f"{number}/{ideas} failed: {exc}")


def write_split() -> None:
    examples = [json.loads(line) for line in CAPTURE_PATH.read_text(encoding="utf-8").splitlines() if line]
    reserved = [s["idea"]["title"] for s in json.loads(LABELLED_SET_PATH.read_text(encoding="utf-8"))]
    train, test = split(examples, reserved)
    for name, rows in (("train", train), ("test", test)):
        (DATA_DIR / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
        )
    total = len(train) + len(test)
    checked = sum(bool(r.get("checked")) for r in examples)
    print(f"train {len(train)}, test {len(test)}, hand-checked {checked}")
    if total < 300:
        print(f"WARNING: {total} examples. The requirement is at least 300.")
    if checked < 60:
        print(f"WARNING: {checked} hand-checked. The requirement is at least 60.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["draft", "split"])
    parser.add_argument("--ideas", type=int, default=60)
    parser.add_argument("--validators-url", default="http://localhost:8006")
    args = parser.parse_args()
    if args.command == "draft":
        draft(args.ideas, args.validators_url)
    else:
        write_split()
