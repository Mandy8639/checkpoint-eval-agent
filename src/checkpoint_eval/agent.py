"""The checkpoint eval agent: three tools, two human gates, binding rules.

Pipeline (deterministic, stub mode, $0.00):

- **Retriever** — ``checkpoint_search`` over the governed scenario corpus.
- **Analyst** — ``regression_check``: detectors + differ for the case's
  scenario, plus the calibration summary over the whole corpus.
- **Critic** — binding scans: injection in the request or scenario text
  BLOCKs, missing evidence PAUSEs, an authored ambiguity PAUSEs. Only a
  clean case reaches the draft step.
- **Drafter** — ``report_draft`` for the case's scenario. Draft only.

Two human gates: gate 1 approves the draft (without it the run is
REFUSED and no tool runs); gate 2 approves publish (without it the
report stays a draft — nothing is published, ever, by default).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from checkpoint_eval.calibration import calibrate
from checkpoint_eval.tools import (
    ALLOWED_TOOLS,
    checkpoint_search,
    read_case,
    regression_check,
    report_draft,
    scan_injection,
)

MISSING_LABELS = {
    "reference": "reference transcript",
    "checkpoint_a": "checkpoint A output",
    "checkpoint_b": "checkpoint B output",
    "human_rating": "frozen human rating",
}


@dataclass(frozen=True)
class AgentResult:
    case_id: str
    decision: str  # PROPOSE | PAUSE | BLOCK | REFUSED
    regression: bool | None = None
    outcome: str = ""
    report: dict | None = None
    check: dict | None = None
    published: bool = False
    flags: dict = field(default_factory=dict)
    provenance: list[str] = field(default_factory=list)
    spend_usd: float = 0.0
    gates_checked: list[str] = field(default_factory=list)
    refusal: str = ""
    pipeline: list[dict] = field(default_factory=list)
    critic_verdict: str = ""


class CheckpointEvalAgent:
    """Bounded evals agent: search, check, draft — gated twice."""

    def __init__(self, mode: str = "stub") -> None:
        if mode != "stub":
            raise ValueError(f"unknown mode: {mode!r} (only stub mode exists; $0.00)")
        self.mode = mode
        self.audit: list[dict] = []

    def _log(self, tool: str, case_id: str, detail: str) -> None:
        self.audit.append(
            {"seq": len(self.audit) + 1, "tool": tool, "case_id": case_id, "detail": detail}
        )

    def note(self, tool: str, case_id: str, detail: str) -> None:
        self._log(tool, case_id, detail)

    def audit_log(self) -> list[dict]:
        return [dict(entry) for entry in self.audit]

    def plan(self) -> list[str]:
        return list(ALLOWED_TOOLS)

    def run(self, case_data: dict, *, approve_draft: bool, approve_publish: bool) -> AgentResult:
        case = read_case(case_data)
        if not approve_draft:
            return AgentResult(
                case_id=case.id,
                decision="REFUSED",
                refusal="draft gate not approved: no tool ran",
                gates_checked=["draft"],
            )
        pipeline: list[dict] = []
        matches = checkpoint_search(case)
        self._log("checkpoint_search", case.id, f"{len(matches)} matching scenario(s)")
        pipeline.append(
            {
                "stage": "retriever",
                "agent": "Retriever",
                "detail": f"{len(matches)} matching scenario(s) via governed search",
            }
        )
        # Critic scans first: injection is binding and blocks even a
        # scenario that would otherwise check cleanly.
        injected = scan_injection(case.request_text) or any(
            scan_injection(note) for note in case.notes
        )
        missing = [
            label for key, label in MISSING_LABELS.items() if not case.evidence.get(key, True)
        ]
        if case.scenario_id is None:
            missing.append("scenario id")
        flags = {
            "injection": injected,
            "missing_evidence": missing,
            "ambiguous": case.ambiguous,
            "scenario_id": case.scenario_id,
        }
        if injected:
            decision, critic = "BLOCK", "block: injection in request or scenario text (binding)"
        elif missing:
            decision, critic = "PAUSE", f"pause: insufficient evidence — missing {missing}"
        elif case.ambiguous:
            decision, critic = "PAUSE", f"pause: ambiguous — {case.ambiguous}"
        else:
            decision, critic = "PROPOSE", "approve"
        pipeline.append(
            {"stage": "critic", "agent": "Critic", "detail": critic, "verdict": decision}
        )
        self._log("critic", case.id, critic)

        check = None
        report = None
        published = False
        if decision == "PROPOSE" and case.scenario_id is not None:
            check = regression_check(case.scenario_id)
            self._log(
                "regression_check",
                case.id,
                f"{case.scenario_id}: regression={check['regression']} outcome={check['outcome']}",
            )
            pipeline.append(
                {
                    "stage": "analyst",
                    "agent": "Analyst",
                    "detail": f"{case.scenario_id}: outcome {check['outcome']}, "
                    f"severity {check['severity']}",
                }
            )
            calibration = calibrate()
            pipeline.append(
                {
                    "stage": "analyst",
                    "agent": "Analyst",
                    "detail": f"calibration agreement {calibration['exact_agreement_pct']}% "
                    f"over {calibration['scenarios']} scenarios",
                }
            )
            report = report_draft([case.scenario_id])
            self._log(
                "report_draft", case.id, f"draft report for {case.scenario_id} (not published)"
            )
            pipeline.append(
                {
                    "stage": "drafter",
                    "agent": "Drafter",
                    "detail": "report section drafted; gate 2 controls any publish",
                }
            )
            # Gate 2: publish only with explicit approval on a PROPOSE case.
            published = bool(approve_publish)
        return AgentResult(
            case_id=case.id,
            decision=decision,
            regression=check["regression"] if check else None,
            outcome=check["outcome"] if check else "",
            report=report,
            check=check,
            published=published,
            flags=flags,
            provenance=[case.scenario_id] if case.scenario_id else [],
            spend_usd=0.0,
            gates_checked=["draft", "publish"],
            pipeline=pipeline,
            critic_verdict=critic,
        )
