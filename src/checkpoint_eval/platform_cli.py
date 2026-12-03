"""CLI for the evaluation platform — usable without the dashboard.

    python -m checkpoint_eval.platform_cli compare \\
        --dataset platform_data/visit_notes_v1.json \\
        --baseline platform_data/fixtures/baseline.json \\
        --candidate platform_data/fixtures/candidate_failing.json \\
        --out platform_data/reports/report-failing.json

Exit codes: 0 = gate PASS, 1 = quality regression (gate FAIL),
2 = invalid or incomplete run (missing file, hash mismatch, unknown
case, malformed fixture).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from checkpoint_eval.platform_dataset import DatasetError, load_dataset
from checkpoint_eval.platform_runner import GATE_PASS, run_comparison
from checkpoint_eval.platform_scorer import FixtureError

EXIT_PASS = 0
EXIT_REGRESSION = 1
EXIT_INVALID = 2


def _load_json(path: str) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FixtureError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise FixtureError(f"file is not valid JSON: {path}: {exc}") from exc


def compare(args: argparse.Namespace) -> int:
    try:
        dataset = load_dataset(args.dataset)
        baseline = _load_json(args.baseline)
        candidate = _load_json(args.candidate)
        report = run_comparison(dataset, baseline, candidate)
    except (DatasetError, FixtureError) as exc:
        print(f"invalid run: {exc}", file=sys.stderr)
        return EXIT_INVALID
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    agg = report["aggregate"]
    print(
        f"run {report['run_id']}: {report['baseline_id']} vs {report['candidate_id']} "
        f"on {report['dataset_id']} v{report['dataset_version']} "
        f"(hash {report['dataset_hash'][:12]}...)"
    )
    print(
        f"gate: {report['gate']} — new missing {agg['new_missing']}, "
        f"new unsupported {agg['new_unsupported']} over {agg['cases']} cases"
    )
    for case in report["cases"]:
        for finding in case["new_missing"] + case["new_unsupported"]:
            print(
                f"  REGRESSION {case['case_id']} [{finding['rubric_item']}] "
                f"{finding['fact_id']}: {finding['reason']}"
            )
    print(f"report written to {out}")
    return EXIT_PASS if report["gate"] == GATE_PASS else EXIT_REGRESSION


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="checkpoint_eval.platform_cli")
    sub = parser.add_subparsers(dest="command", required=True)
    cmp_parser = sub.add_parser("compare", help="compare baseline vs candidate fixtures")
    cmp_parser.add_argument("--dataset", required=True)
    cmp_parser.add_argument("--baseline", required=True)
    cmp_parser.add_argument("--candidate", required=True)
    cmp_parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "compare":
        return compare(args)
    return EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())
