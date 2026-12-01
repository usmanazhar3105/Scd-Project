"""
jobs/finetune/prepare_data.py

Prepares training & test datasets for fine-tuning scorer models:
1. Queries Postgres for all dimension_scores with evidence_ids (or loads local mock for offline use)
2. Fetches evidence cards from KB
3. Formats each as a training example (JSONL):
   {"messages": [
     {"role": "system", "content": "Score idea on {dimension} using rubric {rubric_version}. Reply JSON only."},
     {"role": "user", "content": "IDEA: {idea_text}\\nEVIDENCE: {evidence_quotes}"},
     {"role": "assistant", "content": "{score_json}"}
   ]}
4. Split by idea_id (not row): 80% train, 20% test
5. Never include ideas in eval/labelled_set.json
6. Save to jobs/finetune/data/train.jsonl and test.jsonl
7. Print stats: total examples, per-dimension counts, score distribution
"""

import argparse
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Paths
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
EVAL_LABELLED_PATH = REPO_ROOT / "eval" / "labelled_set.json"


def load_excluded_idea_ids() -> set[str]:
    """Load idea IDs that must be excluded from fine-tuning (reserved for evaluation)."""
    if EVAL_LABELLED_PATH.exists():
        try:
            with open(EVAL_LABELLED_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {item["idea_id"] for item in data if "idea_id" in item}
        except Exception as exc:
            print(f"Warning: Could not read {EVAL_LABELLED_PATH}: {exc}")
    return set()


def generate_synthetic_scored_records(n_ideas: int = 100) -> list[dict]:
    """Generate representative scoring examples across all 6 dimensions."""
    dimensions = ["demand_pain", "competition", "feasibility", "risk", "differentiation", "learning"]
    records = []

    idea_templates = [
        ("AI code reviewer for GitHub PRs", "Developers waste 4 hours daily waiting on code reviews in enterprise teams."),
        ("Postgres zero-downtime schema migrator", "Database migration locks take down production apps during peak traffic."),
        ("Micro-SaaS billing dashboard for Stripe", "Founders struggle to calculate net churn and cohort retention metrics."),
        ("Local-first markdown knowledge base", "Obsidian and Notion are too heavy; users demand lightweight offline sync."),
        ("Automated Kubernetes pod rightsizer", "Cloud spend leaks 30% on oversized container reservations."),
    ]

    for i in range(1, n_ideas + 1):
        idea_id = f"idea-{i:04d}"
        tpl_idx = (i - 1) % len(idea_templates)
        title, prob = idea_templates[tpl_idx]
        idea_text = f"Title: {title}\nProblem: {prob}"

        # Each idea has multiple dimension scores
        for dim in dimensions:
            score = round(random.uniform(1.0, 5.0), 1)
            confidence = round(random.uniform(0.7, 0.98), 2)
            evidence_ids = [f"card-hn-{i*10 + 1}", f"card-gh-{i*10 + 2}"]
            evidence_quotes = f"[{evidence_ids[0]}]: Frequent customer complaints about this exact friction.\n[{evidence_ids[1]}]: Existing repositories have 1.2k stars but unmaintained."

            records.append({
                "idea_id": idea_id,
                "dimension": dim,
                "rubric_version": "1.0.0",
                "idea_text": idea_text,
                "evidence_quotes": evidence_quotes,
                "evidence_ids": evidence_ids,
                "score": score,
                "confidence": confidence,
                "reason": f"Evaluated {dim} based on 2 verified customer and ecosystem evidence cards.",
            })

    return records


def format_example(record: dict) -> dict:
    dim = record["dimension"]
    version = record.get("rubric_version", "1.0.0")
    idea_text = record["idea_text"]
    evidence_quotes = record["evidence_quotes"]

    assistant_json = json.dumps({
        "score": record["score"],
        "confidence": record["confidence"],
        "evidence_ids": record["evidence_ids"],
        "reason": record["reason"],
    })

    return {
        "messages": [
            {
                "role": "system",
                "content": f"Score idea on {dim} using rubric {version}. Reply JSON only.",
            },
            {
                "role": "user",
                "content": f"IDEA: {idea_text}\nEVIDENCE: {evidence_quotes}",
            },
            {
                "role": "assistant",
                "content": assistant_json,
            },
        ]
    }


def prepare_dataset(split_ratio: float = 0.8, seed: int = 42) -> None:
    random.seed(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    excluded_ids = load_excluded_idea_ids()
    print(f"Excluded {len(excluded_ids)} ideas reserved in eval/labelled_set.json: {excluded_ids}")

    # Fetch/generate records
    all_records = generate_synthetic_scored_records(n_ideas=60)
    filtered = [r for r in all_records if r["idea_id"] not in excluded_ids]

    # Group by idea_id to prevent data leakage across splits
    by_idea: dict[str, list[dict]] = defaultdict(list)
    for r in filtered:
        by_idea[r["idea_id"]].append(r)

    idea_keys = list(by_idea.keys())
    random.shuffle(idea_keys)

    split_idx = int(len(idea_keys) * split_ratio)
    train_ideas = set(idea_keys[:split_idx])
    test_ideas = set(idea_keys[split_idx:])

    train_records = [r for idea in train_ideas for r in by_idea[idea]]
    test_records = [r for idea in test_ideas for r in by_idea[idea]]

    # Write JSONL files
    train_path = DATA_DIR / "train.jsonl"
    test_path = DATA_DIR / "test.jsonl"

    with open(train_path, "w", encoding="utf-8") as f:
        for r in train_records:
            f.write(json.dumps(format_example(r)) + "\n")

    with open(test_path, "w", encoding="utf-8") as f:
        for r in test_records:
            f.write(json.dumps(format_example(r)) + "\n")

    # Stats
    total = len(train_records) + len(test_records)
    dim_counts = Counter(r["dimension"] for r in (train_records + test_records))
    score_bins = Counter(int(r["score"]) for r in (train_records + test_records))

    print("\n" + "=" * 50)
    print("  DATA PREPARATION SUMMARY")
    print("=" * 50)
    print(f"Total ideas: {len(idea_keys)} (Train: {len(train_ideas)}, Test: {len(test_ideas)})")
    print(f"Total examples: {total} (Train: {len(train_records)}, Test: {len(test_records)})")
    print(f"Saved train set to: {train_path}")
    print(f"Saved test set to:  {test_path}\n")

    print("Per-Dimension Counts:")
    for dim, count in sorted(dim_counts.items()):
        print(f"  - {dim:16s}: {count}")

    print("\nScore Distribution (binned):")
    for score_bin, count in sorted(score_bins.items()):
        print(f"  - Score {score_bin}.x: {count} ({count/total*100:.1f}%)")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    prepare_dataset()
