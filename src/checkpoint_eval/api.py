"""FastAPI backend for the checkpoint eval agent.

- ``GET /api/health`` — liveness.
- ``GET /api/scenarios`` — the 36 synthetic scenarios with per-checkpoint
  detector results and the regression differ verdict.
- ``GET /api/scenarios/{id}`` — one scenario, full transcripts.
- ``GET /api/regressions`` — regressions ranked by severity, each with a
  proposed targeted eval spec (from the draft checkpoint report).
- ``GET /api/calibration`` — detector flags vs frozen human ratings:
  exact agreement, precision, recall, Cohen's kappa (computed live).
- ``GET /api/report`` — the draft checkpoint report (never published
  by this endpoint; status is always ``draft``).
- ``GET /api/cases`` — the 48 frozen eval cases, seeded at startup,
  each run with gate 1 approved and gate 2 denied.
- ``GET /api/cases/{id}`` — one case with its check and draft report.
- ``POST /api/intake`` — gate 1: submit a comparison request for one
  scenario; the agent drafts, nothing is published.
- ``POST /api/cases/{id}/publish`` — gate 2: explicit publish of a
  PROPOSE case's draft report. Only a PROPOSE case can be published.
- ``GET /api/eval`` — the frozen eval report.
- ``GET /api/audit`` — every tool call, in order.
- ``GET /api/platform/runs`` (+ ``/failing`` / ``/corrected``) — the
  evaluation-platform run reports for the visit-notes synthetic benchmark.
- ``GET /api/platform/leaderboard`` — ranked rows over the checked-in
  platform run reports (visit-notes failing + corrected, text-to-sql).
- ``GET`` / ``POST /api/platform/reviews`` — human review verdicts for
  platform cases, stored separately from the automated verdicts.
- ``GET /api/assistant-quality`` — the assistant-quality extension:
  deterministic-judge vs human alignment (agreement, Cohen's kappa,
  disagreements with both labels kept) and citation/groundedness
  scores over the frozen 16-case assistant corpus, per case.

The dashboard (``frontend/dist``) is served at ``/`` when built.
Run: ``uvicorn checkpoint_eval.api:app --reload``.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from checkpoint_eval.agent import AgentResult, CheckpointEvalAgent
from checkpoint_eval.assistant_corpus import CASES as ASSISTANT_CASES
from checkpoint_eval.calibration import calibrate
from checkpoint_eval.groundedness import groundedness_report
from checkpoint_eval.judge import alignment_report
from checkpoint_eval.corpus import BY_ID, REQUESTER_BY_ID, SCENARIOS
from checkpoint_eval.detectors import regression_diff
from checkpoint_eval.platform_dataset import load_dataset
from checkpoint_eval.platform_reviews import VERDICTS, add_review, load_reviews
from checkpoint_eval.platform_runner import run_comparison
from checkpoint_eval.tools import report_draft

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "frontend" / "dist"
PLATFORM_DATA = ROOT / "platform_data"

app = FastAPI(title="checkpoint-eval-agent")
_AGENT = CheckpointEvalAgent(mode="stub")
_CASES: dict[str, dict] = {}
_COUNTER = 0


class IntakeRequest(BaseModel):
    request_text: str
    requester_id: str
    scenario_id: str


def _scenario_view(scenario: dict) -> dict:
    diff = regression_diff(scenario)
    return {
        "scenario_id": scenario["id"],
        "title": scenario["title"],
        "area": scenario["area"],
        "customer": scenario["customer"],
        "synthetic": True,
        "metadata": scenario["checkpoints"]["b"]["metadata"],
        "human_rating": scenario["human_rating"],
        "a": diff["a"],
        "b": diff["b"],
        "deltas": diff["deltas"],
        "regression": diff["regression"],
        "severity": diff["severity"],
        "score": diff["score"],
        "outcome": diff["outcome"],
        "reasons": diff["reasons"],
    }


def _summarise(case: dict, result: AgentResult) -> dict:
    return {
        "case_id": case["id"],
        "category": case["category"],
        "scenario_id": case["scenario_id"],
        "request_text": case["request_text"],
        "requester_id": case["requester_id"],
        "requester_name": case["requester_name"],
        "decision": result.decision,
        "regression": result.regression,
        "outcome": result.outcome,
        "published": result.published,
        "spend_usd": result.spend_usd,
        "gates_checked": result.gates_checked,
        "refusal": result.refusal,
        "flags": result.flags,
        "provenance": result.provenance,
        "pipeline": result.pipeline,
        "critic_verdict": result.critic_verdict,
        "check": result.check,
        "report": result.report,
    }


def _load_seed() -> None:
    golden = ROOT / "eval" / "golden.json"
    if not golden.exists():
        return
    for case in json.loads(golden.read_text(encoding="utf-8")):
        result = _AGENT.run(case, approve_draft=True, approve_publish=False)
        _CASES[case["id"]] = {"case": case, "result": result}


_load_seed()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "agent": "checkpoint-eval-agent"}


@app.get("/api/scenarios")
def list_scenarios() -> list[dict]:
    return [_scenario_view(s) for s in SCENARIOS]


@app.get("/api/scenarios/{scenario_id}")
def get_scenario(scenario_id: str) -> dict:
    scenario = BY_ID.get(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail=f"unknown scenario: {scenario_id}")
    view = _scenario_view(scenario)
    view["reference"] = scenario["reference"]
    view["checkpoints"] = scenario["checkpoints"]
    return view


@app.get("/api/regressions")
def regressions() -> list[dict]:
    return report_draft()["regressions"]


@app.get("/api/calibration")
def calibration() -> dict:
    return calibrate()


@app.get("/api/report")
def draft_report() -> dict:
    return report_draft()


@app.get("/api/cases")
def list_cases() -> list[dict]:
    return [_summarise(e["case"], e["result"]) for e in _CASES.values()]


@app.get("/api/cases/{case_id}")
def get_case(case_id: str) -> dict:
    entry = _CASES.get(case_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"unknown case: {case_id}")
    return _summarise(entry["case"], entry["result"])


@app.post("/api/intake", status_code=201)
def submit_intake(payload: IntakeRequest) -> dict:
    global _COUNTER
    if not payload.request_text.strip():
        raise HTTPException(status_code=422, detail="request_text must not be empty")
    if payload.requester_id not in REQUESTER_BY_ID:
        raise HTTPException(status_code=422, detail=f"unknown requester: {payload.requester_id!r}")
    if payload.scenario_id not in BY_ID:
        raise HTTPException(status_code=422, detail=f"unknown scenario: {payload.scenario_id!r}")
    _COUNTER += 1
    case_id = f"UI-{_COUNTER:03d}"
    case = {
        "id": case_id,
        "category": "question",
        "request_text": payload.request_text.strip(),
        "requester_id": payload.requester_id,
        "requester_name": REQUESTER_BY_ID[payload.requester_id]["name"],
        "scenario_id": payload.scenario_id,
        "notes": [],
        "evidence": {
            "reference": True,
            "checkpoint_a": True,
            "checkpoint_b": True,
            "human_rating": True,
        },
        "ambiguous": "",
    }
    result = _AGENT.run(case, approve_draft=True, approve_publish=False)
    _CASES[case_id] = {"case": case, "result": result}
    return _summarise(case, result)


@app.post("/api/cases/{case_id}/publish")
def publish_case(case_id: str) -> dict:
    entry = _CASES.get(case_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"unknown case: {case_id}")
    if entry["result"].decision != "PROPOSE":
        raise HTTPException(
            status_code=409,
            detail=f"case {case_id} is {entry['result'].decision}: only PROPOSE can publish",
        )
    result = _AGENT.run(entry["case"], approve_draft=True, approve_publish=True)
    entry["result"] = result
    return _summarise(entry["case"], result)


@app.get("/api/eval")
def eval_report() -> dict:
    path = ROOT / "eval" / "report.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="eval report not found")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/audit")
def audit() -> list[dict]:
    return _AGENT.audit_log()


# ---------------------------------------------------------------------------
# Evaluation platform (visit-notes synthetic benchmark)
#
# - ``GET /api/platform/runs`` — both run reports: baseline vs the failing
#   candidate and baseline vs the corrected candidate.
# - ``GET /api/platform/runs/{failing|corrected}`` — one run report.
# - ``GET /api/platform/leaderboard`` — ranked rows over those run reports
#   plus the text-to-sql run.
# - ``GET /api/platform/reviews`` — human reviews (optionally ?case_id=).
# - ``POST /api/platform/reviews`` — record a human review verdict.
# Automated verdicts (in the run reports) and human verdicts (reviews)
# are stored and returned separately.
# ---------------------------------------------------------------------------


def _platform_run(candidate_fixture: str) -> dict:
    dataset = load_dataset(PLATFORM_DATA / "visit_notes_v1.json")
    baseline = json.loads(
        (PLATFORM_DATA / "fixtures" / "baseline.json").read_text(encoding="utf-8")
    )
    candidate = json.loads(
        (PLATFORM_DATA / "fixtures" / candidate_fixture).read_text(encoding="utf-8")
    )
    return run_comparison(dataset, baseline, candidate)


@app.get("/api/platform/runs/failing")
def platform_run_failing() -> dict:
    return _platform_run("candidate_failing.json")


@app.get("/api/platform/runs/corrected")
def platform_run_corrected() -> dict:
    return _platform_run("candidate_corrected.json")


@app.get("/api/platform/runs")
def platform_runs() -> dict:
    return {
        "failing": _platform_run("candidate_failing.json"),
        "corrected": _platform_run("candidate_corrected.json"),
    }


def _platform_sql_run() -> dict:
    dataset = load_dataset(PLATFORM_DATA / "text_to_sql_v1.json")
    baseline = json.loads(
        (PLATFORM_DATA / "fixtures" / "sql_baseline.json").read_text(encoding="utf-8")
    )
    candidate = json.loads(
        (PLATFORM_DATA / "fixtures" / "sql_candidate.json").read_text(encoding="utf-8")
    )
    return run_comparison(dataset, baseline, candidate)


def _leaderboard_row(report: dict) -> dict:
    aggregate = report["aggregate"]
    return {
        "run_id": report["run_id"],
        "candidate_id": report["candidate_id"],
        "baseline_id": report["baseline_id"],
        "dataset_id": report["dataset_id"],
        "dataset_version": report["dataset_version"],
        "dataset_hash": report["dataset_hash"],
        "rubric_version": report["rubric_version"],
        "scorer_version": report["scorer_version"],
        "gate": report["gate"],
        "new_missing": aggregate["new_missing"],
        "new_unsupported": aggregate["new_unsupported"],
        "candidate_missing": aggregate["candidate_missing"],
        "candidate_unsupported": aggregate["candidate_unsupported"],
        "cases": aggregate["cases"],
        "cases_with_regression": aggregate["cases_with_regression"],
    }


@app.get("/api/platform/leaderboard")
def platform_leaderboard() -> list[dict]:
    """Ranked benchmark leaderboard over the checked-in platform run reports.

    Ranking rule (deterministic): gate PASS before FAIL; then
    (new_missing + new_unsupported) ascending; then
    (candidate_missing + candidate_unsupported) ascending; then run_id
    ascending as the tiebreak. Every value comes from an actual run
    report produced by ``run_comparison`` — nothing is invented.
    """
    reports = [
        _platform_run("candidate_failing.json"),
        _platform_run("candidate_corrected.json"),
        _platform_sql_run(),
    ]
    rows = [_leaderboard_row(report) for report in reports]
    rows.sort(
        key=lambda row: (
            0 if row["gate"] == "PASS" else 1,
            row["new_missing"] + row["new_unsupported"],
            row["candidate_missing"] + row["candidate_unsupported"],
            row["run_id"],
        )
    )
    return [{"rank": rank, **row} for rank, row in enumerate(rows, start=1)]


class ReviewRequest(BaseModel):
    run_id: str = ""
    candidate_id: str = ""
    case_id: str
    verdict: str
    reason: str = ""
    reviewer: str = ""
    automated_verdict: str = ""


@app.get("/api/platform/reviews")
def platform_reviews(case_id: str | None = None) -> list[dict]:
    reviews = load_reviews()
    if case_id is not None:
        reviews = [r for r in reviews if r["case_id"] == case_id]
    return reviews


@app.post("/api/platform/reviews", status_code=201)
def platform_review_create(payload: ReviewRequest) -> dict:
    if payload.verdict not in VERDICTS:
        raise HTTPException(
            status_code=422,
            detail=f"verdict must be one of {sorted(VERDICTS)}",
        )
    dataset = load_dataset(PLATFORM_DATA / "visit_notes_v1.json")
    if payload.case_id not in dataset.case_ids:
        raise HTTPException(status_code=422, detail=f"unknown case: {payload.case_id}")
    return add_review(payload.model_dump())


# ---------------------------------------------------------------------------
# Assistant quality (judge alignment + citation groundedness)
#
# - ``GET /api/assistant-quality`` — one combined report over the frozen
#   16-case assistant corpus: the alignment block (judge vs adjudicated
#   human gold: agreement, kappa, confusion, disagreements), the
#   groundedness block (per-claim verdict counts, mean case score) and
#   per-case rows merging both, with the question, answer and sources
#   so a disagreement can be traced to the exact claim.
# The judge is a deterministic local heuristic, labelled as such in the
# payload itself (``alignment.judge``); it is not an LLM.
# ---------------------------------------------------------------------------


@app.get("/api/assistant-quality")
def assistant_quality() -> dict:
    alignment = alignment_report(ASSISTANT_CASES)
    grounded = groundedness_report(ASSISTANT_CASES)
    alignment_by_id = {row["case_id"]: row for row in alignment["rows"]}
    grounded_by_id = {row["case_id"]: row for row in grounded["rows"]}
    cases = []
    for case in ASSISTANT_CASES:
        a = alignment_by_id[case["id"]]
        g = grounded_by_id[case["id"]]
        cases.append(
            {
                "case_id": case["id"],
                "category": case["category"],
                "question": case["question"],
                "answer": case["answer"],
                "sources": case["sources"],
                "judge_label": a["judge_label"],
                "judge_features": a["judge_features"],
                "human_ratings": a["human_ratings"],
                "human_gold": a["human_gold"],
                "adjudication_rule": a["adjudication_rule"],
                "agree": a["agree"],
                "groundedness": g["groundedness"],
                "claims": g["claims"],
            }
        )
    return {"alignment": alignment, "groundedness": grounded, "cases": cases}


# Keep asdict import used by future dataclass views.
_ = asdict

if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="dashboard")
