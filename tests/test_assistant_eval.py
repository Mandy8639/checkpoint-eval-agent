"""Frozen assistant-quality golden set: integrity + expectation checks.

The full runner (eval/run_assistant_eval.py) is exercised in CI; these
tests pin the golden file's hash and confirm the scorers reproduce the
authored expectations, so a scorer change cannot drift silently.
"""

import hashlib
import json
from pathlib import Path

from checkpoint_eval.assistant_corpus import BY_ID
from checkpoint_eval.groundedness import score_case
from checkpoint_eval.judge import adjudicate, judge_case

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "eval" / "assistant_golden.json"


def _golden() -> dict:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def test_assistant_golden_hash_matches():
    text = GOLDEN.read_text(encoding="utf-8")
    recorded = (ROOT / "eval" / "assistant_golden.sha256").read_text(encoding="utf-8").strip()
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == recorded


def test_assistant_golden_shape():
    golden = _golden()
    assert len(golden["cases"]) == 16
    assert golden["aggregate"]["claims"] == 30
    assert golden["aggregate"]["expected_disagreements"] == 7
    assert golden["aggregate"]["expected_agreement_pct"] == 56.25
    assert golden["aggregate"]["expected_cohens_kappa"] == 0.3253


def test_scorers_reproduce_authored_expectations():
    for gcase in _golden()["cases"]:
        case = BY_ID[gcase["id"]]
        scored = score_case(case)
        assert [c["verdict"] for c in scored["claims"]] == gcase["expected_claim_verdicts"]
        assert scored["groundedness"] == gcase["expected_groundedness"]
        assert judge_case(case)["label"] == gcase["expected_judge_label"]
        assert adjudicate(case["human_ratings"])["gold"] == gcase["expected_human_gold"]


def test_old_golden_set_untouched():
    # The original 48-case golden must stay byte-identical (hash pinned).
    text = (ROOT / "eval" / "golden.json").read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert digest == "3be4dc071788557d475abab303b28746fcbeb348c49f57ceda7e442d58f25359"
