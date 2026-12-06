"""
Pure-Python verdict engine. No LLM calls. The same input gives the same output.
The rules follow section 5 of the project manual.
"""

import json
from pathlib import Path
from typing import Any

from src.config import settings
from src.schemas import (
    DimensionScore,
    EvidenceItem,
    Objection,
    Profile,
    SensitivityResult,
    Suggestion,
    VerdictConfig,
    VerdictResponse,
)

ENGINE_VERSION = "m11@v2"

DIMENSIONS = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
]
# The floor applies to the first five dimensions only.
FLOOR_DIMENSIONS = DIMENSIONS[:5]

MIN_SOURCES = 3
MIN_PLATFORMS = 2
MIN_CONFIDENCE = 0.5
SCORE_STEP = 0.5

OBJECTION_SCORE_PENALTY = 0.5
OBJECTION_MAX_PENALTY = 1.0
OBJECTION_CONFIDENCE_PENALTY = 0.1

CHANGE_HINTS = {
    "demand_pain": "Target a user group that reports this problem more often and with more urgency",
    "competition": "Narrow the idea to a segment with fewer direct competitors",
    "differentiation": "Add a feature that existing products do not have",
    "feasibility": "Cut the first release to a smaller scope",
    "risk": "Remove the legal, privacy or platform dependency",
    "learning": "Include a skill that you want to learn and can show on a CV",
}


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def load_weights_file() -> dict[str, Any]:
    path = Path(settings.WEIGHTS_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Weights config not found at {path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _resolve_config(
    profile: Profile, config: VerdictConfig
) -> tuple[dict[str, float], float, float, float, str]:
    """Return (weights as fractions, T_go, T_no, floor, weights file version)."""
    data = load_weights_file()
    presets = data.get("presets", {})
    preset = presets.get(profile.goal) or presets["startup"]

    raw = config.weights or preset["weights"]
    total = sum(raw.get(d, 0.0) for d in DIMENSIONS)
    if total <= 0:
        raise ValueError("Weights must add to more than zero.")
    # Accepts fractions or percentages.
    weights = {d: raw.get(d, 0.0) / total for d in DIMENSIONS}

    thresholds = preset.get("thresholds", {})
    t_go = config.T_go if config.T_go is not None else thresholds.get("T_go", 70.0)
    t_no = config.T_no if config.T_no is not None else thresholds.get("T_no", 50.0)
    floor = config.floor if config.floor is not None else thresholds.get("floor", 1.5)
    return weights, t_go, t_no, floor, str(data.get("version", "0"))


# ---------------------------------------------------------------------------
# Score helpers
# ---------------------------------------------------------------------------


def apply_objections(
    scores: list[DimensionScore], objections: list[Objection]
) -> list[DimensionScore]:
    """Each accepted objection lowers the score and the confidence of its dimension."""
    accepted: dict[str, int] = {}
    for objection in objections:
        if objection.accepted:
            accepted[objection.dimension] = accepted.get(objection.dimension, 0) + 1

    result = []
    for item in scores:
        count = accepted.get(item.dimension, 0)
        if not count or item.score is None:
            result.append(item)
            continue
        penalty = min(OBJECTION_MAX_PENALTY, count * OBJECTION_SCORE_PENALTY)
        result.append(
            item.model_copy(
                update={
                    "score": max(0.0, item.score - penalty),
                    "confidence": round(
                        max(0.0, item.confidence - count * OBJECTION_CONFIDENCE_PENALTY), 4
                    ),
                }
            )
        )
    return result


def _sources_and_platforms(
    scores: list[DimensionScore], evidence: list[EvidenceItem]
) -> tuple[int, int]:
    """Count independent sources and platforms among the evidence that scores cite."""
    cited = {eid for s in scores for eid in s.evidence_ids}
    sources: set[str] = set()
    platforms: set[str] = set()
    for item in evidence:
        if item.evidence_id not in cited:
            continue
        sources.add(item.url or item.card_id or item.evidence_id.split("#")[0])
        platforms.add(item.source.lower())
    return len(sources), len(platforms)


def _weighted_score(score_map: dict[str, float | None], weights: dict[str, float]) -> float:
    """Sum of weight x score, scaled to 0-100."""
    total = sum(w * ((score_map.get(d) or 0.0) / 5.0) * 100.0 for d, w in weights.items())
    return round(total, 4)


def _confidence(scores: list[DimensionScore], sources: int) -> float:
    confs = [s.confidence for s in scores if s.score is not None]
    mean_conf = sum(confs) / len(confs) if confs else 0.0
    return round(0.7 * mean_conf + 0.3 * min(1.0, sources / 5.0), 4)


def _floor_breach(score_map: dict[str, float | None], floor: float) -> bool:
    return any(
        (value := score_map.get(d)) is not None and value < floor for d in FLOOR_DIMENSIONS
    )


def _threshold_verdict(
    score_map: dict[str, float | None],
    weights: dict[str, float],
    t_go: float,
    t_no: float,
    floor: float,
) -> str:
    # Rounding stops 69.99999 from reading as less than 70.
    final = round(_weighted_score(score_map, weights), 2)
    if final < t_no:
        return "NO-GO"
    if final >= t_go and not _floor_breach(score_map, floor):
        return "GO"
    return "PIVOT"


def _weakest_dimension(score_map: dict[str, float | None], floor: float) -> str | None:
    """A floor breach comes first, then the lowest score."""
    scored = {d: value for d in DIMENSIONS if (value := score_map.get(d)) is not None}
    if not scored:
        return None
    breached = [d for d in scored if d in FLOOR_DIMENSIONS and scored[d] < floor]
    return min(breached or scored, key=lambda d: scored[d])


# ---------------------------------------------------------------------------
# Hard gates
# ---------------------------------------------------------------------------


def _check_gates(
    by_dim: dict[str, DimensionScore],
    sources: int,
    platforms: int,
    profile: Profile,
) -> tuple[dict[str, str], str | None, str]:
    """Return (gate results, first failed gate code, explanation)."""
    gates = {"evidence": "pass", "feasibility": "pass", "risk": "pass", "duplicate": "pass"}
    failures: list[tuple[str, str]] = []

    if sources < MIN_SOURCES or platforms < MIN_PLATFORMS:
        gates["evidence"] = "fail"
        failures.append(
            (
                "INSUFFICIENT_EVIDENCE",
                f"Found {sources} independent source(s) on {platforms} platform(s). "
                f"The gate needs {MIN_SOURCES} sources on {MIN_PLATFORMS} platforms.",
            )
        )

    feasibility = by_dim.get("feasibility")
    effort = feasibility.features.get("estimated_effort_hours") if feasibility else None
    if effort is None:
        gates["feasibility"] = "not_checked"
    else:
        available = profile.hours_per_week * profile.weeks_available * profile.team_size
        if effort > available:
            gates["feasibility"] = "fail"
            failures.append(
                (
                    "NO-GO:hours_gap",
                    f"The build needs about {effort:.0f} hours and you have {available}. "
                    f"The gap is {effort - available:.0f} hours.",
                )
            )

    risk = by_dim.get("risk")
    blocker = risk.features.get("blocker") if risk else None
    if blocker or (risk and risk.score == 0.0):
        gates["risk"] = "fail"
        name = blocker or (risk.reason if risk else None) or "legal or safety blocker"
        failures.append(("NO-GO:blocker", f"Blocker: {name}"))

    competition = by_dim.get("competition")
    differentiation = by_dim.get("differentiation")
    duplicate = competition.features.get("duplicate_product") if competition else None
    if duplicate and not (
        differentiation
        and differentiation.score is not None
        and differentiation.score >= 3.0
    ):
        gates["duplicate"] = "fail"
        failures.append(
            (
                "NO-GO:duplicate",
                f"{duplicate} already offers the same core features. "
                "Differentiation must be 3 or more.",
            )
        )

    if not failures:
        return gates, None, ""
    code, explanation = failures[0]
    return gates, code, explanation


# ---------------------------------------------------------------------------
# Sensitivity
# ---------------------------------------------------------------------------


def _shift_weight(weights: dict[str, float], dim: str, factor: float) -> dict[str, float]:
    """Move one weight. The other weights share the difference in proportion."""
    new_value = weights[dim] * factor
    rest = 1.0 - weights[dim]
    if rest <= 0:
        return dict(weights)
    scale = (1.0 - new_value) / rest
    return {d: new_value if d == dim else w * scale for d, w in weights.items()}


def _sensitivity(
    base_verdict: str,
    scores: list[DimensionScore],
    weights: dict[str, float],
    t_go: float,
    t_no: float,
    floor: float,
) -> SensitivityResult:
    """Each weight moves 20% up and down. The least confident score moves one point."""
    score_map = {s.dimension: s.score for s in scores}
    runs = 0
    flips: list[str] = []

    for dim in DIMENSIONS:
        if weights[dim] <= 0:
            continue
        for factor in (0.8, 1.2):
            runs += 1
            verdict = _threshold_verdict(
                score_map, _shift_weight(weights, dim, factor), t_go, t_no, floor
            )
            if verdict != base_verdict:
                flips.append(f"weight of {dim} x{factor:.1f} gives {verdict}")

    scored = [s for s in scores if s.score is not None]
    if scored:
        weakest = min(
            scored, key=lambda s: (s.confidence, DIMENSIONS.index(s.dimension))
        )
        for delta in (-1.0, 1.0):
            runs += 1
            moved = dict(score_map)
            moved[weakest.dimension] = max(0.0, min(5.0, (weakest.score or 0.0) + delta))
            verdict = _threshold_verdict(moved, weights, t_go, t_no, floor)
            if verdict != base_verdict:
                flips.append(f"score of {weakest.dimension} {delta:+.0f} gives {verdict}")

    return SensitivityResult(runs=runs, flipped=len(flips), flips=flips)


# ---------------------------------------------------------------------------
# What would make this GO
# ---------------------------------------------------------------------------


def _what_would_make_go(
    verdict: str,
    stability: str,
    scores: list[DimensionScore],
    weights: dict[str, float],
    t_go: float,
    t_no: float,
    floor: float,
) -> list[Suggestion]:
    """
    Find the smallest single-score changes. For a borderline GO the target is a
    stable GO. For any other verdict the target is GO.
    """
    if verdict == "GO" and stability == "STABLE":
        return []
    need_stable = verdict == "GO"

    def reaches_goal(candidate: list[DimensionScore]) -> tuple[bool, float]:
        score_map = {s.dimension: s.score for s in candidate}
        total = round(_weighted_score(score_map, weights), 2)
        if _threshold_verdict(score_map, weights, t_go, t_no, floor) != "GO":
            return False, total
        if need_stable:
            result = _sensitivity("GO", candidate, weights, t_go, t_no, floor)
            if result.flipped:
                return False, total
        return True, total

    found: list[tuple[float, Suggestion]] = []
    for index, item in enumerate(scores):
        if item.score is None:
            continue
        target = item.score
        while target < 5.0:
            target = min(5.0, target + SCORE_STEP)
            candidate = list(scores)
            candidate[index] = item.model_copy(update={"score": target})
            ok, total = reaches_goal(candidate)
            if ok:
                found.append(
                    (
                        target - item.score,
                        Suggestion(
                            change=f"{CHANGE_HINTS[item.dimension]} (raise {item.dimension} "
                            f"from {item.score:g} to {target:g}).",
                            dimension=item.dimension,
                            current_score=item.score,
                            target_score=target,
                            new_score=total,
                            new_verdict="GO",
                        ),
                    )
                )
                break

    if found:
        found.sort(key=lambda pair: (pair[0], -(pair[1].new_score or 0)))
        return [suggestion for _, suggestion in found[:3]]
    return [
        Suggestion(
            change="No single change is enough. Improve the weakest dimensions together."
        )
    ]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def compute_verdict(
    idea_id: str,
    version: int,
    scores: list[DimensionScore],
    profile: Profile,
    verdict_config: VerdictConfig,
    evidence: list[EvidenceItem] | None = None,
    objections: list[Objection] | None = None,
    run_id: str | None = None,
) -> VerdictResponse:
    weights, t_go, t_no, floor, weights_version = _resolve_config(profile, verdict_config)

    # Keep the six dimensions only, one each, in a fixed order.
    given = {s.dimension: s for s in apply_objections(scores, objections or [])}
    ordered = [given.get(d) or DimensionScore(dimension=d) for d in DIMENSIONS]
    by_dim = {s.dimension: s for s in ordered}
    score_map = {s.dimension: s.score for s in ordered}

    sources, platforms = _sources_and_platforms(ordered, evidence or [])
    confidence = _confidence(ordered, sources)
    gates, gate_code, gate_reason = _check_gates(by_dim, sources, platforms, profile)
    unscored = [s.dimension for s in ordered if s.score is None]

    rubric_versions = sorted({s.rubric_version for s in ordered if s.rubric_version})
    response: dict[str, Any] = {
        "idea_id": idea_id,
        "version": version,
        "run_id": run_id,
        "confidence": confidence,
        "gates": gates,
        "gate_failed": gate_code,
        "weights": {d: round(w * 100, 2) for d, w in weights.items()},
        "thresholds": {"T_go": t_go, "T_no": t_no, "floor": floor},
        "scores": ordered,
        "weighted_scores": {
            d: round(weights[d] * ((score_map[d] or 0.0) / 5.0) * 100.0, 4)
            for d in DIMENSIONS
        },
        "weakest_dimension": _weakest_dimension(score_map, floor),
        "versions": {
            "engine": ENGINE_VERSION,
            "rubrics": ",".join(rubric_versions) or "unknown",
            "profile_weights": weights_version,
        },
    }

    # --- Missing evidence: say what is missing and do not guess ---
    missing: list[str] = []
    if gates["evidence"] == "fail":
        missing.append(gate_reason if gate_code == "INSUFFICIENT_EVIDENCE" else "Too few sources.")
    missing.extend(f"No evidence to score {d}." for d in unscored)

    if gate_code == "INSUFFICIENT_EVIDENCE" or (unscored and not gate_code):
        return VerdictResponse(
            **response | {"gate_failed": gate_code or "INSUFFICIENT_EVIDENCE:unscored"},
            verdict="INSUFFICIENT_EVIDENCE",
            score=0.0,
            missing=missing,
            what_would_make_go=[
                Suggestion(change="Collect more evidence for the missing items.")
            ],
            reason=" ".join(missing),
        )

    final_score = round(_weighted_score(score_map, weights), 2)

    if gate_code:
        return VerdictResponse(
            **response,
            verdict="NO-GO",
            score=final_score,
            what_would_make_go=[Suggestion(change=gate_reason)],
            reason=f"Hard gate failed. {gate_reason}",
        )

    if confidence < MIN_CONFIDENCE:
        message = f"Confidence {confidence:.2f} is below {MIN_CONFIDENCE}."
        return VerdictResponse(
            **response | {"gate_failed": "LOW_CONFIDENCE"},
            verdict="INSUFFICIENT_EVIDENCE",
            score=final_score,
            missing=[message],
            reason=message,
        )

    verdict = _threshold_verdict(score_map, weights, t_go, t_no, floor)
    sensitivity = _sensitivity(verdict, ordered, weights, t_go, t_no, floor)
    stability = "BORDERLINE" if sensitivity.flipped else "STABLE"
    weakest = response["weakest_dimension"]

    if verdict == "GO":
        reason = f"Score {final_score:g} is at least {t_go:g} and no score is below the floor."
    elif verdict == "NO-GO":
        reason = f"Score {final_score:g} is below {t_no:g}."
    elif _floor_breach(score_map, floor):
        reason = f"{weakest} is below the floor of {floor:g}."
    else:
        reason = f"Score {final_score:g} is below {t_go:g}. The weakest dimension is {weakest}."

    return VerdictResponse(
        **response,
        verdict=verdict,
        stability=stability,
        score=final_score,
        sensitivity=sensitivity,
        what_would_make_go=_what_would_make_go(
            verdict, stability, ordered, weights, t_go, t_no, floor
        ),
        reason=reason,
    )
