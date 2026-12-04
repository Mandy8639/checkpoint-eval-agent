"""Run the frozen assistant-quality eval (stub only, $0.00).

Verifies assistant_golden.sha256, then checks, per case: the
groundedness scorer's per-claim verdicts equal the authored
expectations, the case groundedness score matches, the deterministic
judge's label matches the authored expectation, the adjudicated human
gold label matches (majority vote / tie-break), and the disagreement
flag matches. Finally the computed alignment aggregate (agreement %,
Cohen's kappa, disagreement count) must equal the aggregate authored
into the golden set from the expected labels alone.

Writes eval/assistant_report.json. Exit 1 on any mismatch — this is
the regression gate for the judge and groundedness scorers.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from checkpoint_eval.assistant_corpus import BY_ID  # noqa: E402
from checkpoint_eval.groundedness import groundedness_report, score_case  # noqa: E402
from checkpoint_eval.judge import adjudicate, alignment_report, judge_case  # noqa: E402


def main() -> None:
    golden_path = ROOT / "eval" / "assistant_golden.json"
    text = golden_path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    recorded = (ROOT / "eval" / "assistant_golden.sha256").read_text(encoding="utf-8").strip()
    assert digest == recorded, f"assistant golden hash mismatch: {digest} != {recorded}"
    golden = json.loads(text)
    golden_cases = golden["cases"]
    assert len(golden_cases) == 16, f"expected 16 cases, got {len(golden_cases)}"

    results = []
    passed = 0
    for gcase in golden_cases:
        case = BY_ID[gcase["id"]]
        scored = score_case(case)
        verdicts = [c["verdict"] for c in scored["claims"]]
        judge = judge_case(case)
        verdict = adjudicate(case["human_ratings"])
        disagreement = judge["label"] != verdict["gold"]
        checks = {
            "claim_verdicts": verdicts == gcase["expected_claim_verdicts"],
            "groundedness": scored["groundedness"] == gcase["expected_groundedness"],
            "judge_label": judge["label"] == gcase["expected_judge_label"],
            "human_gold": verdict["gold"] == gcase["expected_human_gold"],
            "disagreement": disagreement == gcase["expected_disagreement"],
        }
        ok = all(checks.values())
        passed += int(ok)
        results.append(
            {
                "case_id": gcase["id"],
                "category": gcase["category"],
                "passed": ok,
                "checks": checks,
                "claim_verdicts": verdicts,
                "groundedness": scored["groundedness"],
                "judge_label": judge["label"],
                "human_gold": verdict["gold"],
                "adjudication_rule": verdict["rule"],
                "disagreement": disagreement,
            }
        )

    cases = [BY_ID[g["id"]] for g in golden_cases]
    alignment = alignment_report(cases)
    grounded = groundedness_report(cases)
    expected_agg = golden["aggregate"]
    aggregate_ok = (
        alignment["exact_agreement_pct"] == expected_agg["expected_agreement_pct"]
        and alignment["cohens_kappa"] == expected_agg["expected_cohens_kappa"]
        and len(alignment["disagreements"]) == expected_agg["expected_disagreements"]
    )
    report = {
        "eval": "assistant-quality frozen eval (deterministic judge, $0.00)",
        "total": len(golden_cases),
        "passed": passed,
        "failed": len(golden_cases) - passed,
        "aggregate_match": aggregate_ok,
        "golden_sha256": digest,
        "alignment": {k: v for k, v in alignment.items() if k != "rows"},
        "groundedness": {k: v for k, v in grounded.items() if k != "rows"},
        "results": results,
    }
    out = ROOT / "eval" / "assistant_report.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"assistant eval: {passed}/{len(golden_cases)} cases passed")
    print(
        f"judge alignment: agreement {alignment['exact_agreement_pct']}% "
        f"kappa {alignment['cohens_kappa']} "
        f"disagreements {len(alignment['disagreements'])} "
        f"(aggregate match: {aggregate_ok})"
    )
    print(
        f"groundedness: {grounded['verdict_counts']} over {grounded['claims']} claims, "
        f"mean case score {grounded['mean_case_groundedness']}"
    )
    print(f"assistant golden sha256: {digest}")
    print(f"wrote {out}")
    if passed != len(golden_cases) or not aggregate_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
