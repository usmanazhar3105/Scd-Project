"""
Pure-Python verdict engine — no LLM calls.
All logic is deterministic and unit-testable.
"""

import json
import logging
from pathlib import Path
from typing import Any

from src.config import settings
from src.schemas import (
    DimensionScore,
    Profile,
    SensitivityResult,
    VerdictConfig,
    VerdictResponse,
)

logger = logging.getLogger("verdict_engine")

DIMENSIONS = ["demand_pain", "competition", "feasibility", "risk", "differentiation", "learning"]


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

def _load_weights_config(goal: str) -> dict[str, Any]:
    """Load preset from weights.json."""
    path = Path(settings.WEIGHTS_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Weights config not found at {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    presets = data.get("presets", {})
    if goal not in presets:
        # Fallback to startup
        logger.warning("Goal '%s' not found in weights config; falling back to 'startup'.", goal)
        goal = "startup"
    return presets[goal]


def _resolve_config(
    profile: Profile, verdict_config: VerdictConfig
) -> tuple[dict[str, float], float, float, float]:
    """
    Returns (weights, T_go, T_no, floor).
    Uses request overrides first, then weights.json preset.
    """
    preset = _load_weights_config(profile.goal)
    weights = verdict_config.weights if verdict_config.weights else preset["weights"]
    thresholds = preset.get("thresholds", {})
    T_go = verdict_config.T_go if verdict_config.T_go is not None else thresholds.get("T_go", 70.0)
    T_no = verdict_config.T_no if verdict_config.T_no is not None else thresholds.get("T_no", 50.0)
    floor = verdict_config.floor if verdict_config.floor is not None else thresholds.get("floor", 1.5)
    return weights, T_go, T_no, floor


# ---------------------------------------------------------------------------
# Score helpers
# ---------------------------------------------------------------------------

def _score_map(scores: list[DimensionScore]) -> dict[str, float | None]:
    return {s.dimension: s.score for s in scores}


def _conf_map(scores: list[DimensionScore]) -> dict[str, float]:
    return {s.dimension: s.confidence for s in scores}


def _evidence_ids_all(scores: list[DimensionScore]) -> list[str]:
    ids: list[str] = []
    for s in scores:
        ids.extend(s.evidence_ids)
    return ids


def _sources_and_platforms(scores: list[DimensionScore]) -> tuple[int, int]:
    """Count unique sources and platforms inferred from evidence_ids."""
    # Heuristic: source encoded in prefix of evidence_id (e.g. "hn-", "gh-", "re-", "ph-")
    source_prefixes = set()
    platform_prefixes = set()
    platform_map = {
        "hn": "hackernews",
        "gh": "github",
        "re": "reddit",
        "ph": "producthunt",
    }
    for s in scores:
        for eid in s.evidence_ids:
            # Try source from evidence_id prefix
            prefix = eid.split("-")[0].lower() if "-" in eid else eid[:2].lower()
            source_prefixes.add(prefix)
            platform_prefixes.add(platform_map.get(prefix, prefix))
    return len(source_prefixes), len(platform_prefixes)


def _weighted_score(score_map: dict[str, float | None], weights: dict[str, float]) -> float:
    """Compute final_score = sum(weight * score / 5 * 100) → 0-100 scale."""
    total = 0.0
    for dim, weight in weights.items():
        sc = score_map.get(dim)
        if sc is not None:
            total += weight * (sc / 5.0) * 100.0
    return round(total, 4)


def _confidence(scores: list[DimensionScore], sources_count: int) -> float:
    confs = [s.confidence for s in scores if s.score is not None]
    mean_conf = sum(confs) / len(confs) if confs else 0.0
    source_factor = min(1.0, sources_count / 5.0)
    return round(0.7 * mean_conf + 0.3 * source_factor, 4)


def _weakest_dimension(score_map: dict[str, float | None], weights: dict[str, float]) -> str | None:
    scored = {d: s for d, s in score_map.items() if s is not None and d in weights}
    if not scored:
        return None
    return min(scored, key=lambda d: scored[d] * weights.get(d, 1.0))


# ---------------------------------------------------------------------------
# Hard gates
# ---------------------------------------------------------------------------

def _check_gates(
    score_map: dict[str, float | None],
    sources: int,
    platforms: int,
) -> str | None:
    """Return gate name that failed, or None if all pass."""
    # 1. Evidence gate
    if sources < 3 or platforms < 2:
        return "INSUFFICIENT_EVIDENCE"

    # 2. Feasibility gate
    feasibility = score_map.get("feasibility")
    if feasibility is not None and feasibility < 1.5:
        return "NO-GO:hours_gap"

    # 3. Risk gate
    risk = score_map.get("risk")
    if risk is not None and risk == 0.0:
        return "NO-GO:blocker"

    # 4. Duplicate gate
    competition = score_map.get("competition")
    differentiation = score_map.get("differentiation")
    if (
        competition is not None
        and differentiation is not None
        and competition < 1.5
        and differentiation < 3.0
    ):
        return "NO-GO:duplicate"

    return None


# ---------------------------------------------------------------------------
# Sensitivity analysis
# ---------------------------------------------------------------------------

def _run_verdict_simple(
    score_map: dict[str, float | None],
    weights: dict[str, float],
    T_go: float,
    T_no: float,
    floor: float,
) -> str:
    """Simplified verdict computation (no gates, no sensitivity) for sensitivity sweeps."""
    final = _weighted_score(score_map, weights)
    any_below_floor = any(
        s is not None and s < floor
        for d, s in score_map.items()
        if d in weights
    )
    if final >= T_go and not any_below_floor:
        return "GO"
    elif final >= T_no:
        return "PIVOT"
    else:
        return "NO-GO"


def _sensitivity(
    base_verdict: str,
    score_map: dict[str, float | None],
    weights: dict[str, float],
    T_go: float,
    T_no: float,
    floor: float,
) -> SensitivityResult:
    """
    Re-run verdict with:
    - Each weight ±20%
    - Weakest score ±1
    If any run changes verdict → BORDERLINE, else STABLE.
    """
    flipping: list[str] = []

    def perturb_weights(dim_key: str, factor: float) -> dict[str, float]:
        new_w = dict(weights)
        new_w[dim_key] = new_w.get(dim_key, 0) * factor
        total = sum(new_w.values())
        if total > 0:
            new_w = {k: v / total for k, v in new_w.items()}
        return new_w

    # Weight perturbations
    for dim in list(weights.keys()):
        for factor in (0.8, 1.2):
            new_w = perturb_weights(dim, factor)
            v = _run_verdict_simple(score_map, new_w, T_go, T_no, floor)
            if v != base_verdict:
                flipping.append(f"weight[{dim}] ×{factor:.1f} → {v}")

    # Score perturbations on scored dimensions
    for dim, sc in score_map.items():
        if sc is None:
            continue
        for delta in (-1.0, 1.0):
            new_sm = dict(score_map)
            new_sm[dim] = max(0.0, min(5.0, sc + delta))
            v = _run_verdict_simple(new_sm, weights, T_go, T_no, floor)
            if v != base_verdict:
                flipping.append(f"score[{dim}] {delta:+.0f} → {v}")

    stability = "BORDERLINE" if flipping else "STABLE"
    return SensitivityResult(stability=stability, flipping_scenarios=flipping)


# ---------------------------------------------------------------------------
# What-would-make-GO
# ---------------------------------------------------------------------------

def _what_would_make_go(
    score_map: dict[str, float | None],
    weights: dict[str, float],
    T_go: float,
    floor: float,
) -> list[dict]:
    """Find smallest score bumps (+1 each) that flip verdict to GO."""
    suggestions: list[dict] = []
    for dim, sc in score_map.items():
        if sc is None:
            continue
        new_sm = dict(score_map)
        new_sm[dim] = min(5.0, sc + 1.0)
        new_final = _weighted_score(new_sm, weights)
        any_floor = any(
            s is not None and s < floor
            for d, s in new_sm.items()
            if d in weights
        )
        if new_final >= T_go and not any_floor:
            suggestions.append({
                "dimension": dim,
                "current_score": sc,
                "bumped_to": new_sm[dim],
                "new_final_score": new_final,
                "action": f"Improve '{dim}' by 1 point → new score {new_final:.1f} (≥ T_go={T_go})",
            })
    return suggestions


# ---------------------------------------------------------------------------
# Main compute function
# ---------------------------------------------------------------------------

def compute_verdict(
    idea_id: str,
    version: str,
    scores: list[DimensionScore],
    profile: Profile,
    verdict_config: VerdictConfig,
) -> VerdictResponse:
    weights, T_go, T_no, floor = _resolve_config(profile, verdict_config)
    score_map = _score_map(scores)
    sources, platforms = _sources_and_platforms(scores)

    # --- Hard gates ---
    gate = _check_gates(score_map, sources, platforms)
    if gate:
        confidence = _confidence(scores, sources)
        return VerdictResponse(
            idea_id=idea_id,
            version=version,
            verdict=gate if gate == "INSUFFICIENT_EVIDENCE" else "NO-GO",
            score=0.0,
            confidence=confidence,
            weighted_scores={},
            gate_failed=gate,
            sensitivity=SensitivityResult(stability="STABLE"),
            what_would_make_go=[],
            reason=f"Hard gate failed: {gate}",
        )

    # --- Weighted score ---
    final_score = _weighted_score(score_map, weights)
    per_dim = {
        dim: round(weights.get(dim, 0) * ((score_map.get(dim) or 0) / 5.0) * 100.0, 4)
        for dim in weights
    }

    # --- Confidence ---
    confidence = _confidence(scores, sources)
    if confidence < 0.5:
        return VerdictResponse(
            idea_id=idea_id,
            version=version,
            verdict="INSUFFICIENT_EVIDENCE",
            score=final_score,
            confidence=confidence,
            weighted_scores=per_dim,
            gate_failed="LOW_CONFIDENCE",
            sensitivity=SensitivityResult(stability="STABLE"),
            what_would_make_go=[],
            reason=f"Confidence {confidence:.2f} < 0.5 — insufficient evidence quality.",
        )

    # --- Threshold verdict ---
    any_below_floor = any(
        s is not None and s < floor
        for d, s in score_map.items()
        if d in weights
    )

    weakest = _weakest_dimension(score_map, weights)

    if final_score >= T_go and not any_below_floor:
        verdict = "GO"
        reason = f"Score {final_score:.1f} ≥ T_go={T_go} and all dimensions above floor."
    elif final_score >= T_no:
        verdict = "PIVOT"
        reason = f"Score {final_score:.1f} ≥ T_no={T_no} but < T_go={T_go}. Weakest: {weakest}."
    else:
        verdict = "NO-GO"
        reason = f"Score {final_score:.1f} < T_no={T_no}."

    # --- Sensitivity ---
    sensitivity = _sensitivity(verdict, score_map, weights, T_go, T_no, floor)

    # --- What-would-make-GO ---
    wwmg = _what_would_make_go(score_map, weights, T_go, floor) if verdict != "GO" else []

    return VerdictResponse(
        idea_id=idea_id,
        version=version,
        verdict=verdict,
        score=final_score,
        confidence=confidence,
        weighted_scores=per_dim,
        weakest_dimension=weakest,
        gate_failed=None,
        sensitivity=sensitivity,
        what_would_make_go=wwmg,
        reason=reason,
    )
