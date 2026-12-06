"""Hand-check labels, one at a time. Saves after every answer, so you can stop and resume.

    python jobs/finetune/check_data.py test  --by "Your Name"    # data/test.jsonl (all 72)
    python jobs/finetune/check_data.py train --by "Your Name"    # data/train.jsonl
    python jobs/finetune/check_data.py eval  --by "Your Name"    # eval/labelled_set.json (10)

For each item: read the prompt, then decide if the label is right.
    Enter        the label is correct
    a number     the correct score (1 to 5) for a scorer line
    GO / NO-GO / CONDITIONAL   the correct verdict for an eval item
    s            skip for now     q   save and quit
Only lines you answer get "checked": true, with your name and the date.
"""

import argparse
import json
import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FILES = {
    "test": ROOT / "jobs" / "finetune" / "data" / "test.jsonl",
    "train": ROOT / "jobs" / "finetune" / "data" / "train.jsonl",
    "eval": ROOT / "eval" / "labelled_set.json",
}
VERDICTS = {"GO", "NO-GO", "CONDITIONAL"}


def load(kind: str) -> list[dict]:
    text = FILES[kind].read_text(encoding="utf-8")
    if kind == "eval":
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def save(kind: str, rows: list[dict]) -> None:
    path = FILES[kind]
    tmp = path.with_suffix(path.suffix + ".tmp")
    if kind == "eval":
        tmp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


def is_checked(kind: str, row: dict) -> bool:
    return bool(row.get("hand_checked" if kind == "eval" else "checked"))


def show(kind: str, row: dict, n: int, total: int) -> None:
    print("\n" + "=" * 78 + f"\n[{n}/{total}]")
    if kind == "eval":
        print(f"IDEA: {row['idea']['title']}\n  {row['idea']['description']}")
        print(f"PROFILE: {json.dumps(row['profile'])}")
        print(f"LABEL: verdict {row['human_verdict']}  scores {json.dumps(row['human_scores'])}")
        print(f"NOTES: {row.get('notes', '')}")
        return
    system, user, answer = row["messages"]
    print(f"TASK: {system['content']}\n{user['content']}")
    label = json.loads(answer["content"])
    print(f"LABEL: score {label['score']}  evidence {label.get('evidence_ids')}\n  reason: {label.get('reason')}")


def apply(kind: str, row: dict, reply: str, by: str) -> bool:
    """Record the answer. Returns False when the reply is not understood."""
    if reply:
        if kind == "eval":
            if reply.upper() not in VERDICTS:
                return False
            row.setdefault("original_verdict", row["human_verdict"])
            row["human_verdict"] = reply.upper()
        else:
            try:
                score = float(reply)
            except ValueError:
                return False
            if not 1 <= score <= 5:
                return False
            answer = row["messages"][-1]
            label = json.loads(answer["content"])
            row.setdefault("original_score", label["score"])
            label["score"] = score
            answer["content"] = json.dumps(label)
    row["hand_checked" if kind == "eval" else "checked"] = True
    row["checked_by"] = by
    row["checked_on"] = date.today().isoformat()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=FILES)
    parser.add_argument("--by", required=True, help="your real name")
    args = parser.parse_args()

    rows = load(args.kind)
    todo = [r for r in rows if not is_checked(args.kind, r)]
    print(f"{len(rows) - len(todo)} of {len(rows)} already checked.")
    for n, row in enumerate(todo, 1):
        show(args.kind, row, n, len(todo))
        while True:
            reply = input("Enter = correct, value = fix, s = skip, q = quit > ").strip()
            if reply.lower() in {"s", "q"} or apply(args.kind, row, reply, args.by):
                break
            print("Not understood.")
        if reply.lower() == "q":
            break
        if reply.lower() != "s":
            save(args.kind, rows)
    done = sum(is_checked(args.kind, r) for r in rows)
    print(f"\n{done} of {len(rows)} checked in {FILES[args.kind]}.")


if __name__ == "__main__":
    main()
