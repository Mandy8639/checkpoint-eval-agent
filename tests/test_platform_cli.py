import json
from pathlib import Path

from checkpoint_eval.platform_cli import main

DATA = Path(__file__).resolve().parents[1] / "platform_data"


def _compare(tmp_path, candidate, dataset="visit_notes_v1.json"):
    out = tmp_path / "report.json"
    code = main(
        [
            "compare",
            "--dataset",
            str(DATA / dataset),
            "--baseline",
            str(DATA / "fixtures" / "baseline.json"),
            "--candidate",
            str(DATA / "fixtures" / candidate),
            "--out",
            str(out),
        ]
    )
    return code, out


def test_cli_failing_candidate_exit_1(tmp_path):
    code, out = _compare(tmp_path, "candidate_failing.json")
    assert code == 1
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["gate"] == "FAIL"


def test_cli_corrected_candidate_exit_0(tmp_path):
    code, out = _compare(tmp_path, "candidate_corrected.json")
    assert code == 0
    assert json.loads(out.read_text(encoding="utf-8"))["gate"] == "PASS"


def test_cli_missing_file_exit_2(tmp_path):
    code, _ = _compare(tmp_path, "does-not-exist.json")
    assert code == 2


def test_cli_reproducible_report_file(tmp_path):
    code1, out1 = _compare(tmp_path, "candidate_failing.json")
    first = out1.read_text(encoding="utf-8")
    code2, out2 = _compare(tmp_path, "candidate_failing.json")
    assert code1 == code2 == 1
    assert out2.read_text(encoding="utf-8") == first
