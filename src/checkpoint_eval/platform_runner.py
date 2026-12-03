"""Baseline-vs-candidate runner and release gate for the platform layer.

Gate policy: a candidate FAILS iff it introduces a regression against the
baseline — a required fact the baseline preserved that the candidate now
misses (a *newly* missing fact), or an unsupported assertion the baseline
did not make (a *new* unsupported assertion). Absolute counts alone do
not fail a candidate; only new-vs-baseline regressions do.

Reports are deterministic: the same dataset + fixtures always produce a
byte-identical report (no timestamps, stable ordering, ``run_id`` derived
from a hash of the inputs).
"""

from __future__ import annotations

import hashlib
import json

from checkpoint_eval.platform_dataset import Dataset
from checkpoint_eval.platform_scorer import (
    RUBRIC_VERSION,
    RULE_MISSING,
    RULE_UNSUPPORTED,
    SCORER_VERSION,
    score_case,
    validate_fixture,
)

GATE_PASS = "PASS"
GATE_FAIL = "FAIL"


def _fixture_hash(fixture: dict) -> str:
    canonical = json.dumps(fixture, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_comparison(dataset: Dataset, baseline: dict, candidate: dict) -> dict:
    """Score baseline and candidate fixtures over the dataset; apply the gate."""
    baseline_id = validate_fixture(baseline, dataset)
    candidate_id = validate_fixture(candidate, dataset)
    run_seed = "|".join(
        [
            dataset.dataset_id,
            dataset.version,
            dataset.hash,
            baseline_id,
            _fixture_hash(baseline),
            candidate_id,
            _fixture_hash(candidate),
            RUBRIC_VERSION,
            SCORER_VERSION,
        ]
    )
    run_id = "RUN-" + hashlib.sha256(run_seed.encode("utf-8")).hexdigest()[:12]

    case_reports = []
    totals = {
        "cases": 0,
        "baseline_missing": 0,
        "baseline_unsupported": 0,
        "candidate_missing": 0,
        "candidate_unsupported": 0,
        "new_missing": 0,
        "new_unsupported": 0,
        "cases_with_regression": 0,
    }
    for case in dataset.cases:
        case_id = case["id"]
        baseline_assertions = baseline["outputs"].get(case_id, {}).get("assertions", [])
        candidate_assertions = candidate["outputs"].get(case_id, {}).get("assertions", [])
        base = score_case(case, baseline_assertions)
        cand = score_case(case, candidate_assertions)
        base_missing_ids = {item["fact_id"] for item in base["missing"]}
        base_unsupported_ids = {item["fact_id"] for item in base["unsupported"]}
        facts_by_id = {fact["fact_id"]: fact for fact in case["required_facts"]}

        new_missing = []
        for item in cand["missing"]:
            if item["fact_id"] not in base_missing_ids:
                new_missing.append(
                    {
                        "rubric_item": RULE_MISSING,
                        "fact_id": item["fact_id"],
                        "text": item["text"],
                        "evidence_excerpt": item["evidence_excerpt"],
                        "reason": (
                            f"Candidate newly misses required fact {item['fact_id']} "
                            f"('{item['text']}') that the baseline preserved; the "
                            f'transcript states: "{item["evidence_excerpt"]}"'
                        ),
                    }
                )
        new_unsupported = []
        for item in cand["unsupported"]:
            if item["fact_id"] not in base_unsupported_ids:
                fact = facts_by_id.get(item["fact_id"])
                new_unsupported.append(
                    {
                        "rubric_item": RULE_UNSUPPORTED,
                        "fact_id": item["fact_id"],
                        "text": item["text"],
                        "evidence_excerpt": fact["evidence_excerpt"] if fact else "",
                        "reason": (
                            f"Candidate newly asserts {item['fact_id']} "
                            f"('{item['text']}'), which is not a required fact of "
                            f"{case_id}; no transcript excerpt supports it"
                        ),
                    }
                )
        verdict = GATE_FAIL if (new_missing or new_unsupported) else GATE_PASS
        totals["cases"] += 1
        totals["baseline_missing"] += len(base["missing"])
        totals["baseline_unsupported"] += len(base["unsupported"])
        totals["candidate_missing"] += len(cand["missing"])
        totals["candidate_unsupported"] += len(cand["unsupported"])
        totals["new_missing"] += len(new_missing)
        totals["new_unsupported"] += len(new_unsupported)
        if verdict == GATE_FAIL:
            totals["cases_with_regression"] += 1
        case_reports.append(
            {
                "case_id": case_id,
                "phenomenon": case.get("phenomenon", ""),
                "transcript": case["transcript"],
                "required_facts": case["required_facts"],
                "baseline_assertions": baseline_assertions,
                "candidate_assertions": candidate_assertions,
                "baseline_missing": base["missing"],
                "baseline_unsupported": base["unsupported"],
                "missing": cand["missing"],
                "unsupported": cand["unsupported"],
                "new_missing": new_missing,
                "new_unsupported": new_unsupported,
                "automated_verdict": verdict,
            }
        )

    gate = GATE_FAIL if (totals["new_missing"] or totals["new_unsupported"]) else GATE_PASS
    return {
        "run_id": run_id,
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "dataset_hash": dataset.hash,
        "rubric_version": RUBRIC_VERSION,
        "scorer_version": SCORER_VERSION,
        "baseline_id": baseline_id,
        "candidate_id": candidate_id,
        "gate": gate,
        "aggregate": totals,
        "cases": case_reports,
    }
