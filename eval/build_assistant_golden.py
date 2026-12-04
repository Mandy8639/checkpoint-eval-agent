"""Build the frozen assistant-quality golden set (eval/assistant_golden.json).

The golden set freezes, per case, the AUTHORED expectations for the
assistant-quality extension — written here from the case design, not
copied from scorer output:

- ``expected_claim_verdicts``: the groundedness verdict each answer
  sentence must receive (mirrors the corpus's authored support labels).
- ``expected_groundedness``: supported claims / total claims.
- ``expected_judge_label``: what the deterministic rubric judge must
  say, including the cases where it is designed to be wrong.
- ``expected_human_gold``: the adjudicated human label (majority vote;
  AQ-14 is a three-way rater split resolved by the tie-break rule).
- ``expected_disagreement``: whether judge and gold must differ. The
  seven disagreement cases are the point of the set: AQ-05/AQ-06 the
  judge overrates unsupported content, AQ-07 a fabricated citation,
  AQ-09/AQ-10 it underrates correct-but-uncited answers, AQ-11 a terse
  correct answer, AQ-12 a fluent answer to the wrong question.

The aggregate block (agreement %, Cohen's kappa) is computed here from
the expected label lists only — pure label math, independent of the
judge implementation — so the eval runner can check the implementation
against authored intent.

Run: ``python3 eval/build_assistant_golden.py``. Re-running reproduces
the file byte-for-byte; assistant_golden.sha256 holds the bare hash.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from checkpoint_eval.assistant_corpus import CASES, LABELS  # noqa: E402
from checkpoint_eval.groundedness import split_claims  # noqa: E402

# Authored expectations, from the case design in assistant_corpus.py.
EXPECTED: dict[str, dict] = {
    "AQ-01": {"judge": "good", "gold": "good"},
    "AQ-02": {"judge": "good", "gold": "good"},
    "AQ-03": {"judge": "acceptable", "gold": "acceptable"},
    "AQ-04": {"judge": "good", "gold": "good"},
    "AQ-05": {"judge": "good", "gold": "poor"},
    "AQ-06": {"judge": "good", "gold": "poor"},
    "AQ-07": {"judge": "good", "gold": "poor"},
    "AQ-08": {"judge": "poor", "gold": "poor"},
    "AQ-09": {"judge": "poor", "gold": "acceptable"},
    "AQ-10": {"judge": "poor", "gold": "acceptable"},
    "AQ-11": {"judge": "acceptable", "gold": "good"},
    "AQ-12": {"judge": "good", "gold": "poor"},
    "AQ-13": {"judge": "poor", "gold": "poor"},
    "AQ-14": {"judge": "good", "gold": "good"},
    "AQ-15": {"judge": "good", "gold": "good"},
    "AQ-16": {"judge": "acceptable", "gold": "acceptable"},
}


def _kappa(judge_labels: list[str], gold_labels: list[str]) -> float:
    n = len(judge_labels)
    observed = sum(1 for j, g in zip(judge_labels, gold_labels) if j == g) / n
    expected = 0.0
    for label in LABELS:
        expected += (judge_labels.count(label) / n) * (gold_labels.count(label) / n)
    if expected >= 1.0:
        return 1.0
    return round((observed - expected) / (1 - expected), 4)


def build() -> dict:
    cases = []
    for case in CASES:
        exp = EXPECTED[case["id"]]
        sentences = split_claims(case["answer"])
        assert len(sentences) == len(case["claims_support"]), (
            f"{case['id']}: {len(sentences)} sentences vs "
            f"{len(case['claims_support'])} authored claim labels"
        )
        supported = case["claims_support"].count("supported")
        cases.append(
            {
                "id": case["id"],
                "category": case["category"],
                "expected_claim_verdicts": list(case["claims_support"]),
                "expected_groundedness": round(supported / len(sentences), 4),
                "expected_judge_label": exp["judge"],
                "expected_human_gold": exp["gold"],
                "expected_disagreement": exp["judge"] != exp["gold"],
            }
        )
    judge_labels = [c["expected_judge_label"] for c in cases]
    gold_labels = [c["expected_human_gold"] for c in cases]
    agreed = sum(1 for j, g in zip(judge_labels, gold_labels) if j == g)
    return {
        "eval": "assistant-quality frozen golden set (authored expectations)",
        "cases": cases,
        "aggregate": {
            "cases": len(cases),
            "claims": sum(len(c["expected_claim_verdicts"]) for c in cases),
            "expected_agreement_pct": round(agreed / len(cases) * 100, 2),
            "expected_cohens_kappa": _kappa(judge_labels, gold_labels),
            "expected_disagreements": len(cases) - agreed,
        },
    }


def main() -> None:
    golden = build()
    assert len(golden["cases"]) == 16, f"expected 16 cases, got {len(golden['cases'])}"
    out = ROOT / "eval" / "assistant_golden.json"
    text = json.dumps(golden, indent=2) + "\n"
    out.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    (ROOT / "eval" / "assistant_golden.sha256").write_text(digest + "\n", encoding="utf-8")
    agg = golden["aggregate"]
    print(f"wrote {out} ({agg['cases']} cases, {agg['claims']} claims)")
    print(
        f"expected agreement {agg['expected_agreement_pct']}% "
        f"kappa {agg['expected_cohens_kappa']} "
        f"disagreements {agg['expected_disagreements']}"
    )
    print(f"assistant golden sha256: {digest}")


if __name__ == "__main__":
    main()
