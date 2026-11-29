"""Calibration: detector regression flags vs the frozen human ratings.

Computed for real over the whole scenario corpus on every call — no
number here is stored or hard-coded. Cohen's kappa is computed from the
observed agreement and the agreement expected from the two marginals.
"""

from __future__ import annotations

from checkpoint_eval.corpus import SCENARIOS
from checkpoint_eval.detectors import regression_diff


def calibrate(scenarios: list[dict] | None = None) -> dict:
    scenarios = SCENARIOS if scenarios is None else scenarios
    tp = fp = fn = tn = 0
    rows = []
    for scenario in scenarios:
        predicted = regression_diff(scenario)["regression"]
        human = bool(scenario["human_rating"]["regression"])
        if predicted and human:
            tp += 1
        elif predicted and not human:
            fp += 1
        elif not predicted and human:
            fn += 1
        else:
            tn += 1
        rows.append(
            {
                "scenario_id": scenario["id"],
                "detector_regression": predicted,
                "human_regression": human,
                "agree": predicted == human,
            }
        )
    total = len(scenarios)
    agreement = round((tp + tn) / total, 4) if total else 0.0
    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    # Cohen's kappa from the marginals.
    p_human = (tp + fn) / total if total else 0.0
    p_detector = (tp + fp) / total if total else 0.0
    expected = p_human * p_detector + (1 - p_human) * (1 - p_detector)
    kappa = round((agreement - expected) / (1 - expected), 4) if expected < 1 else 1.0
    return {
        "scenarios": total,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "exact_agreement_pct": round(agreement * 100, 2),
        "precision": precision,
        "recall": recall,
        "cohens_kappa": kappa,
        "rows": rows,
    }
