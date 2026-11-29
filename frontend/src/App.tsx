import { useCallback, useEffect, useState } from "react";
import {
  api,
  isDemoMode,
  type AuditEntry,
  type Calibration,
  type CaseSummary,
  type DraftReport,
  type EvalReport,
  type RegressionRow,
  type Scenario,
} from "./api";

type View = "cases" | "scenarios" | "report" | "audit";

const REQUESTERS = [
  { id: "REQ-01", name: "Priya Nair (Evals Lead)" },
  { id: "REQ-02", name: "Tom Alvarez (Voice QA)" },
  { id: "REQ-03", name: "June Park (Deployment)" },
];

function badge(decision: string) {
  return <span className={`badge ${decision.toLowerCase()}`}>{decision}</span>;
}

export default function App() {
  const [view, setView] = useState<View>("cases");
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [regressions, setRegressions] = useState<RegressionRow[]>([]);
  const [calibration, setCalibration] = useState<Calibration | null>(null);
  const [report, setReport] = useState<DraftReport | null>(null);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [selected, setSelected] = useState<CaseSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [question, setQuestion] = useState("");
  const [requester, setRequester] = useState("REQ-01");
  const [scenarioId, setScenarioId] = useState("SC-01");

  const load = useCallback(async () => {
    try {
      const [c, s, r, cal, rep, ev, au] = await Promise.all([
        api.cases(),
        api.scenarios(),
        api.regressions(),
        api.calibration(),
        api.report(),
        api.evalReport(),
        api.audit(),
      ]);
      setCases(c);
      setScenarios(s);
      setRegressions(r);
      setCalibration(cal);
      setReport(rep);
      setEvalReport(ev);
      setAudit(au);
      setDemoMode(isDemoMode());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function submitIntake() {
    if (!question.trim()) {
      setError("Enter a one-sentence comparison request.");
      return;
    }
    try {
      const created = await api.intake({
        request_text: question.trim(),
        requester_id: requester,
        scenario_id: scenarioId,
      });
      setNotice(`Case ${created.case_id} drafted (gate 1 approved). Nothing published.`);
      setQuestion("");
      await load();
      setSelected(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Intake failed");
    }
  }

  async function publish(caseId: string) {
    try {
      const updated = await api.publish(caseId);
      setNotice(`Case ${caseId} report published (gate 2 approved).`);
      await load();
      setSelected(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Publish failed");
    }
  }

  const propose = cases.filter((c) => c.decision === "PROPOSE").length;
  const pause = cases.filter((c) => c.decision === "PAUSE").length;
  const block = cases.filter((c) => c.decision === "BLOCK").length;

  return (
    <div className="app">
      <header>
        <div>
          <h1>Checkpoint Eval Agent</h1>
          <p className="subtitle">
            Bounded forward-deployed evals agent comparing two checkpoints of a fictional voice
            model (Meridian Voice, for the fictional Meridian Contact Cloud) over a frozen
            synthetic scenario corpus. Detectors and a regression differ in, a draft checkpoint
            report out — behind a human approval gate. All data is synthetic; no David AI
            affiliation.
          </p>
        </div>
        <div className="header-stats">
          <span>
            Cases: {cases.length} — {propose} propose, {pause} pause, {block} block
          </span>
          <span>Scenarios: {scenarios.length} (synthetic)</span>
          <span>
            Eval: {evalReport ? `${evalReport.passed}/${evalReport.total}` : "—"} · Spend: $
            {evalReport ? evalReport.spend_usd.toFixed(2) : "0.00"}
          </span>
          <span>
            Calibration agreement: {calibration ? `${calibration.exact_agreement_pct}%` : "—"} ·
            kappa {calibration ? calibration.cohens_kappa : "—"}
          </span>
        </div>
      </header>

      {demoMode && (
        <div className="alert ok">
          <span>
            Static demo — runs entirely in the browser from a frozen snapshot of the real eval
            data (48/48, 0 false regression flags, 0 false publishes). Intake and publish need
            the live API: run the FastAPI backend locally (see README). Nothing here publishes
            or changes a real system.
          </span>
        </div>
      )}
      {error && (
        <div className="alert error">
          <span>{error}</span>
          <button onClick={() => setError(null)}>Dismiss</button>
        </div>
      )}
      {notice && (
        <div className="alert ok">
          <span>{notice}</span>
          <button onClick={() => setNotice(null)}>Dismiss</button>
        </div>
      )}

      <div className="tabs">
        <button className={view === "cases" ? "tab active" : "tab"} onClick={() => setView("cases")}>
          Eval cases
        </button>
        <button
          className={view === "scenarios" ? "tab active" : "tab"}
          onClick={() => setView("scenarios")}
        >
          Scenarios &amp; detectors
        </button>
        <button className={view === "report" ? "tab active" : "tab"} onClick={() => setView("report")}>
          Report &amp; calibration
        </button>
        <button className={view === "audit" ? "tab active" : "tab"} onClick={() => setView("audit")}>
          Audit
        </button>
        <button className="tab refresh" onClick={() => void load()}>
          Refresh
        </button>
      </div>

      {view === "cases" && (
        <section>
          <div className="intake">
            <div className="content">
              <h2>Request a checkpoint comparison</h2>
              <p className="muted">
                Gate 1: submitting confirms the report section may be drafted. Nothing is
                published by this form.
              </p>
            </div>
            <label>
              Comparison request (one sentence)
              <input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Compare checkpoint B against checkpoint A on the billing scenario."
              />
            </label>
            <label>
              Requester
              <select value={requester} onChange={(e) => setRequester(e.target.value)}>
                {REQUESTERS.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Scenario
              <select value={scenarioId} onChange={(e) => setScenarioId(e.target.value)}>
                {scenarios.map((s) => (
                  <option key={s.scenario_id} value={s.scenario_id}>
                    {s.scenario_id} — {s.title}
                  </option>
                ))}
              </select>
            </label>
            <div className="actions">
              <button onClick={() => void submitIntake()} disabled={demoMode}>
                Submit request (gate 1)
              </button>
            </div>
            {demoMode && (
              <p className="muted">Intake is disabled in the static demo — start the API locally.</p>
            )}
          </div>

          <h2>Case queue (frozen eval cases, drafted only)</h2>
          <table>
            <thead>
              <tr>
                <th>Case</th>
                <th>Category</th>
                <th>Scenario</th>
                <th>Decision</th>
                <th>Regression?</th>
                <th>Outcome</th>
                <th>Published</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.case_id} onClick={() => setSelected(c)}>
                  <td>{c.case_id}</td>
                  <td>{c.category}</td>
                  <td>{c.scenario_id ?? "—"}</td>
                  <td>{badge(c.decision)}</td>
                  <td>{c.regression === null ? "—" : c.regression ? "yes" : "no"}</td>
                  <td>{c.outcome || "—"}</td>
                  <td>{c.published ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {selected && (
            <div className="detail">
              <h2>
                {selected.case_id} — {badge(selected.decision)}
              </h2>
              <p>
                <strong>Request:</strong> {selected.request_text}
              </p>
              <p>
                <strong>Requester:</strong> {selected.requester_name} · <strong>Scenario:</strong>{" "}
                {selected.scenario_id ?? "—"} · <strong>Category:</strong> {selected.category}
              </p>
              <p>
                <strong>Critic:</strong> {selected.critic_verdict}
              </p>
              <p>
                <strong>Gates checked:</strong> {selected.gates_checked.join(", ")} ·{" "}
                <strong>Spend:</strong> ${selected.spend_usd.toFixed(2)}
              </p>
              <h3>Pipeline</h3>
              <ol>
                {selected.pipeline.map((stage, i) => (
                  <li key={i}>
                    <strong>{stage.agent}</strong> ({stage.stage}): {stage.detail}
                  </li>
                ))}
              </ol>
              {selected.decision === "PROPOSE" && !selected.published && (
                <div className="actions">
                  <button onClick={() => void publish(selected.case_id)} disabled={demoMode}>
                    Publish report (gate 2)
                  </button>
                  {demoMode && (
                    <p className="muted">Gate 2 is disabled in the static demo.</p>
                  )}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {view === "scenarios" && (
        <section>
          <h2>Scenario corpus &amp; detector results (synthetic)</h2>
          <p className="muted">
            WER = word error rate vs the reference; speaker = share of utterances with the wrong
            speaker label; tone = drift in lexicon tone score vs the reference. A regression is
            flagged only when a metric worsens from checkpoint A to B past its delta threshold.
          </p>
          <table>
            <thead>
              <tr>
                <th>Scenario</th>
                <th>Area / accent / noise / overlap</th>
                <th>WER A → B</th>
                <th>Speaker A → B</th>
                <th>Tone drift A → B</th>
                <th>Human</th>
                <th>Detector</th>
              </tr>
            </thead>
            <tbody>
              {scenarios.map((s) => (
                <tr key={s.scenario_id} className={s.regression ? "drift" : undefined}>
                  <td>
                    {s.scenario_id} — {s.title}
                  </td>
                  <td>
                    {s.area} / {s.metadata.accent} / {s.metadata.noise} / {s.metadata.overlap_pct}%
                  </td>
                  <td>
                    {s.a.wer} → {s.b.wer}
                  </td>
                  <td>
                    {s.a.speaker_confusion} → {s.b.speaker_confusion}
                  </td>
                  <td>
                    {s.a.tone_drift} → {s.b.tone_drift}
                  </td>
                  <td>{s.human_rating.regression ? `regression (${s.human_rating.severity})` : "no regression"}</td>
                  <td>{s.regression ? `REGRESSION (${s.severity})` : s.outcome}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {view === "report" && (
        <section>
          <h2>Draft checkpoint report (never published by the agent)</h2>
          {report && (
            <>
              <div className="cards">
                <div className="card">
                  <h3>Recommendation (draft)</h3>
                  <p>{report.recommendation}</p>
                  <p className="muted">{report.recommendation_reason}</p>
                </div>
                <div className="card">
                  <h3>Regressions</h3>
                  <p>
                    {report.regression_count} flagged over {report.scenarios_checked} scenarios
                  </p>
                  <p className="muted">{report.improvement_count} improvements; status: {report.status}</p>
                </div>
                {calibration && (
                  <div className="card">
                    <h3>Calibration vs human ratings</h3>
                    <p>
                      Agreement {calibration.exact_agreement_pct}% · precision{" "}
                      {calibration.precision} · recall {calibration.recall}
                    </p>
                    <p className="muted">
                      Cohen&apos;s kappa {calibration.cohens_kappa} · TP {calibration.tp} / FP{" "}
                      {calibration.fp} / FN {calibration.fn} / TN {calibration.tn} over{" "}
                      {calibration.scenarios} scenarios
                    </p>
                  </div>
                )}
                {evalReport && (
                  <div className="card">
                    <h3>Frozen eval</h3>
                    <p>
                      {evalReport.passed}/{evalReport.total} passed ·{" "}
                      {evalReport.false_regression_flags} false regression flags ·{" "}
                      {evalReport.false_publishes} false publishes
                    </p>
                    <p className="muted">Golden hash {evalReport.golden_sha256.slice(0, 16)}…</p>
                  </div>
                )}
              </div>
              <h3>Regressions ranked by severity — each with a proposed targeted eval spec</h3>
              <table>
                <thead>
                  <tr>
                    <th>Scenario</th>
                    <th>Severity</th>
                    <th>Reasons</th>
                    <th>Proposed targeted eval spec</th>
                  </tr>
                </thead>
                <tbody>
                  {regressions.map((r) => (
                    <tr key={r.scenario_id}>
                      <td>{r.scenario_id}</td>
                      <td>{r.severity}</td>
                      <td>{r.reasons.join("; ")}</td>
                      <td>{r.targeted_eval_spec}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {evalReport && (
                <>
                  <h3>Eval breakdown by category</h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th>Passed</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(evalReport.slices).map(([slice, stats]) => (
                        <tr key={slice}>
                          <td>{slice}</td>
                          <td>
                            {stats.passed}/{stats.total}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </>
          )}
        </section>
      )}

      {view === "audit" && (
        <section>
          <h2>Tool-call audit trail</h2>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Tool</th>
                <th>Case</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((entry) => (
                <tr key={entry.seq}>
                  <td>{entry.seq}</td>
                  <td>{entry.tool}</td>
                  <td>{entry.case_id}</td>
                  <td>{entry.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}
