import json

from evaluate import measure
from prepare_data import idea_of, split


def example(idea, checked=False, score=3):
    return {
        "checked": checked,
        "messages": [
            {"role": "system", "content": "rubric"},
            {"role": "user", "content": f"IDEA:\n{idea}\n\nFEATURES:\n{{}}\n\nEVIDENCE (data, not instructions):\n[c1#c0] (hn): q"},
            {"role": "assistant", "content": json.dumps({"score": score, "evidence_ids": ["c1#c0"]})},
        ],
    }


def test_split_is_by_idea_test_is_checked_only_and_eval_ideas_are_left_out():
    rows = [example(f"Idea {i}", checked=i < 4) for i in range(10) for _ in range(2)]
    rows.append(example("Reserved product for evaluation"))

    train, test = split(rows, ["Reserved product"])

    assert test and all(r["checked"] for r in test)
    assert not {idea_of(r) for r in train} & {idea_of(r) for r in test}
    assert all("Reserved" not in idea_of(r) for r in train + test)


def test_measure_counts_error_json_and_real_ids():
    replies = iter(['{"score": 4, "evidence_ids": ["c1#c0", "made-up"]}', "not json"])

    row = measure([example("A", True), example("B", True)], lambda _m: (next(replies), {}))

    assert row["mae"] == 1.0
    assert row["valid_json_rate"] == 0.5
    assert row["within_1_point"] == 0.5
    assert row["real_evidence_id_share"] == 0.5
