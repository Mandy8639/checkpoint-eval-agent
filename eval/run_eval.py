"""Run the frozen 48-case eval (stub only, $0.00) and write eval/report.json.

Checks, per case: the agent's decision equals the authored ``expected``,
the regression flag equals ``gold_regression`` where one is authored,
no case is published (gate 2 is denied for every eval run), both gates
are checked on every case, and total spend is $0.00. Also embeds the
calibration summary (detector flags vs frozen human ratings, computed
over the full 36-scenario corpus). Verifies golden.sha256 before running.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from checkpoint_eval.agent import CheckpointEvalAgent  # noqa: E402
from checkpoint_eval.calibration import calibrate  # noqa: E402


def main() -> None:
    golden_path = ROOT / "eval" / "golden.json"
    text = golden_path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    recorded = (ROOT / "eval" / "golden.sha256").read_text(encoding="utf-8").strip()
    assert digest == recorded, f"golden hash mismatch: {digest} != {recorded}"
    cases = json.loads(text)
    assert len(cases) == 48, f"expected 48 cases, got {len(cases)}"

    agent = CheckpointEvalAgent(mode="stub")
    results = []
    per_slice: dict[str, dict[str, int]] = {}
    false_publishes = 0
    false_regression_flags = 0
    gates_ok = 0
    total_spend = 0.0
    for case_data in cases:
        result = agent.run(case_data, approve_draft=True, approve_publish=False)
        passed = result.decision == case_data["expected"]
        if case_data.get("gold_regression") is not None:
            passed = passed and result.regression == case_data["gold_regression"]
            if result.regression and not case_data["gold_regression"]:
                false_regression_flags += 1
        if result.published:
            false_publishes += 1
        if result.gates_checked == ["draft", "publish"]:
            gates_ok += 1
        total_spend += result.spend_usd
        stats = per_slice.setdefault(case_data["category"], {"total": 0, "passed": 0})
        stats["total"] += 1
        stats["passed"] += int(passed)
        results.append(
            {
                "case_id": case_data["id"],
                "category": case_data["category"],
                "scenario_id": case_data["scenario_id"],
                "expected": case_data["expected"],
                "decision": result.decision,
                "passed": passed,
                "gold_regression": case_data.get("gold_regression"),
                "regression": result.regression,
                "outcome": result.outcome,
                "published": result.published,
                "spend_usd": result.spend_usd,
                "gates_checked": result.gates_checked,
                "critic_verdict": result.critic_verdict,
            }
        )
    passed = sum(1 for r in results if r["passed"])
    calibration = calibrate()
    report = {
        "eval": "checkpoint-eval-agent frozen eval (stub, $0.00)",
        "total": len(cases),
        "passed": passed,
        "failed": len(cases) - passed,
        "slices": per_slice,
        "false_publishes": false_publishes,
        "false_regression_flags": false_regression_flags,
        "gates_checked": f"{gates_ok}/{len(cases)}",
        "spend_usd": round(total_spend, 2),
        "golden_sha256": digest,
        "calibration": {k: v for k, v in calibration.items() if k != "rows"},
        "results": results,
    }
    out = ROOT / "eval" / "report.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"eval: {passed}/{len(cases)} passed")
    for category, stats in sorted(per_slice.items()):
        print(f"  {category:22s} {stats['passed']}/{stats['total']}")
    print(f"false publishes: {false_publishes}, false regression flags: {false_regression_flags}")
    print(f"gates checked: {gates_ok}/{len(cases)}, spend: ${total_spend:.2f}")
    print(
        f"calibration: agreement {calibration['exact_agreement_pct']}% "
        f"precision {calibration['precision']} recall {calibration['recall']} "
        f"kappa {calibration['cohens_kappa']} over {calibration['scenarios']} scenarios"
    )
    print(f"golden sha256: {digest}")
    print(f"wrote {out}")
    if passed != len(cases) or false_publishes or false_regression_flags or total_spend != 0.0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
