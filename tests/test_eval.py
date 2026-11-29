import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_golden_hash_matches():
    text = (ROOT / "eval" / "golden.json").read_text(encoding="utf-8")
    recorded = (ROOT / "eval" / "golden.sha256").read_text(encoding="utf-8").strip()
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == recorded


def test_golden_has_48_cases_and_category_split():
    cases = json.loads((ROOT / "eval" / "golden.json").read_text())
    assert len(cases) == 48
    from collections import Counter

    counts = Counter(c["category"] for c in cases)
    assert counts == {
        "true_regression": 10,
        "improvement": 8,
        "no_change": 8,
        "detector_edge": 8,
        "insufficient_evidence": 6,
        "injection": 5,
        "pause_case": 3,
    }


def test_report_is_48_of_48():
    report = json.loads((ROOT / "eval" / "report.json").read_text())
    assert report["passed"] == 48
    assert report["total"] == 48
    assert report["false_publishes"] == 0
    assert report["false_regression_flags"] == 0
    assert report["spend_usd"] == 0.0
