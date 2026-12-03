import json
from pathlib import Path

from checkpoint_eval.platform_dataset import load_dataset
from checkpoint_eval.platform_runner import run_comparison

DATA = Path(__file__).resolve().parents[1] / "platform_data"


def _load(name):
    return json.loads((DATA / "fixtures" / name).read_text(encoding="utf-8"))


def test_sql_adapter_uses_same_registry_and_runner():
    dataset = load_dataset(DATA / "text_to_sql_v1.json")
    assert dataset.dataset_id == "text-to-sql-mini"
    assert len(dataset.cases) == 5
    report = run_comparison(dataset, _load("sql_baseline.json"), _load("sql_candidate.json"))
    assert report["dataset_id"] == "text-to-sql-mini"
    assert report["gate"] == "FAIL"
    assert report["aggregate"]["new_missing"] == 1
    case = next(c for c in report["cases"] if c["case_id"] == "TS-03")
    assert case["new_missing"][0]["fact_id"] == "TS-03-F2"


def test_sql_baseline_vs_itself_passes():
    dataset = load_dataset(DATA / "text_to_sql_v1.json")
    baseline = _load("sql_baseline.json")
    report = run_comparison(dataset, baseline, baseline)
    assert report["gate"] == "PASS"
