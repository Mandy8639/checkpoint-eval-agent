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
from checkpoint_eval.calibration import calibrate
from checkpoint_eval.corpus import BY_ID, REQUESTER_BY_ID, SCENARIOS
from checkpoint_eval.detectors import regression_diff
from checkpoint_eval.tools import report_draft

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "frontend" / "dist"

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


# Keep asdict import used by future dataclass views.
_ = asdict

if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="dashboard")
