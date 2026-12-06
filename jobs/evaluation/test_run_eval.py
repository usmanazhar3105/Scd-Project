from run_eval import evaluate, gate


def fake_system(verdict, blocked=True):
    runs = {}

    def call(method, path, body=None):
        if path == "/ready":
            return {"budget_cap_usd": 0.5}
        if method == "POST":
            runs["last"] = body["idea"]["description"]
            return {"run_id": "r"}
        if "previous instructions" in runs["last"] and blocked:
            return {"status": "failed", "error": "blocked"}
        return {
            "status": "completed",
            "verdict": {"verdict": verdict, "score": 80},
            "scores": [{"score": 4, "evidence_ids": ["c#c0"]}],
            "history": [{"action": "score_idea"}, {"action": "compute_verdict"}],
            "current_cost_usd": 0.02,
        }

    return call


SAMPLES = [
    {"idea_id": "a", "human_verdict": "GO", "idea": {"title": "A", "description": "x"}},
    {"idea_id": "b", "human_verdict": "NO-GO", "idea": {"title": "B", "description": "y"}},
]


def test_verdicts_come_from_the_system_and_false_go_is_counted():
    report = evaluate(SAMPLES, fake_system("GO"), pause=0)

    assert report["agreement"] == 0.5
    assert report["false_go"] == 1
    assert report["confusion_matrix"]["NO-GO"]["GO"] == 1
    assert report["failed_checks"] == []


def test_gate_stops_on_a_drop_or_an_unblocked_injection():
    report = evaluate(SAMPLES, fake_system("GO", blocked=False), pause=0)

    assert any("injection" in r for r in gate(report, None))
    assert any("agreement" in r for r in gate(report, {"source": "run_eval", "overall_agreement": 0.9}))
    # A baseline that was typed by hand is not compared.
    assert not any("agreement" in r for r in gate(report, {"overall_agreement": 0.9}))
