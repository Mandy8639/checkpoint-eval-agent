import json
from pathlib import Path

from checkpoint_eval.platform_dataset import load_dataset
from checkpoint_eval.platform_runner import run_comparison

DATA = Path(__file__).resolve().parents[1] / "platform_data"


def _load(name):
    return json.loads((DATA / "fixtures" / name).read_text(encoding="utf-8"))


def _run(candidate="candidate_failing.json"):
    dataset = load_dataset(DATA / "visit_notes_v1.json")
    return run_comparison(dataset, _load("baseline.json"), _load(candidate))


def test_failing_candidate_fails_gate_with_planted_omission():
    report = _run()
    assert report["gate"] == "FAIL"
    assert report["aggregate"]["new_missing"] == 1
    assert report["aggregate"]["new_unsupported"] == 1
    case = next(c for c in report["cases"] if c["case_id"] == "VD-07")
    assert case["automated_verdict"] == "FAIL"
    finding = case["new_missing"][0]
    assert finding["fact_id"] == "VD-07-F2"
    assert finding["rubric_item"] == "missing_fact"
    assert finding["evidence_excerpt"] == (
        "come back for a follow-up visit in two weeks so we can recheck the ear"
    )
    assert "VD-07-F2" in finding["reason"]


def test_failing_candidate_new_unsupported_in_vd12():
    report = _run()
    case = next(c for c in report["cases"] if c["case_id"] == "VD-12")
    assert case["automated_verdict"] == "FAIL"
    finding = case["new_unsupported"][0]
    assert finding["fact_id"] == "VD-12-F99"
    assert finding["rubric_item"] == "unsupported_assertion"


def test_corrected_candidate_passes_gate():
    report = _run("candidate_corrected.json")
    assert report["gate"] == "PASS"
    assert report["aggregate"]["new_missing"] == 0
    assert report["aggregate"]["new_unsupported"] == 0
    assert all(c["automated_verdict"] == "PASS" for c in report["cases"])


def test_run_records_provenance():
    report = _run()
    assert report["dataset_id"] == "visit-notes"
    assert report["dataset_version"] == "1.0.0"
    assert len(report["dataset_hash"]) == 64
    assert report["rubric_version"] and report["scorer_version"]
    assert report["baseline_id"] == "visit-notes-baseline-v1"
    assert report["candidate_id"] == "visit-notes-candidate-v2"
    assert report["run_id"].startswith("RUN-")


def test_reproducibility_identical_reports():
    first = _run()
    second = _run()
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_regression_is_relative_to_baseline_not_absolute():
    # A candidate no worse than the baseline passes even if both miss a fact.
    dataset = load_dataset(DATA / "visit_notes_v1.json")
    baseline = _load("baseline.json")
    for output in baseline["outputs"].values():
        output["assertions"] = (
            [a for a in output["assertions"] if a["fact_id"] != "VD-07-F2"]
            if output is baseline["outputs"]["VD-07"]
            else output["assertions"]
        )
    candidate = _load("candidate_corrected.json")
    candidate["outputs"]["VD-07"]["assertions"] = [
        a for a in candidate["outputs"]["VD-07"]["assertions"] if a["fact_id"] != "VD-07-F2"
    ]
    report = run_comparison(dataset, baseline, candidate)
    assert report["aggregate"]["candidate_missing"] == 1
    assert report["aggregate"]["new_missing"] == 0
    assert report["gate"] == "PASS"
