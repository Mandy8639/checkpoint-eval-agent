import { useCallback, useEffect, useState } from "react";
import {
  api,
  isDemoMode,
  type AssistantCase,
  type AssistantQuality,
  type AuditEntry,
  type Calibration,
  type CaseSummary,
  type DraftReport,
  type EvalReport,
  type PlatformCase,
  type PlatformLeaderboardRow,
  type PlatformReview,
  type PlatformRuns,
  type RegressionRow,
  type Scenario,
} from "./api";

type View = "cases" | "scenarios" | "report" | "audit" | "platform" | "assistant";
type RunKey = "failing" | "corrected";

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
  const [platformRuns, setPlatformRuns] = useState<PlatformRuns | null>(null);
  const [leaderboard, setLeaderboard] = useState<PlatformLeaderboardRow[]>([]);
  const [runKey, setRunKey] = useState<RunKey>("failing");
  const [platformCaseId, setPlatformCaseId] = useState<string>("VD-07");
  const [reviews, setReviews] = useState<PlatformReview[]>([]);
  const [reviewVerdict, setReviewVerdict] = useState("agree");
  const [reviewReason, setReviewReason] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [assistant, setAssistant] = useState<AssistantQuality | null>(null);
  const [aqCaseId, setAqCaseId] = useState<string>("AQ-05");

  const load = useCallback(async () => {
    try {
      const [c, s, r, cal, rep, ev, au, aq] = await Promise.all([
        api.cases(),
        api.scenarios(),
        api.regressions(),
        api.calibration(),
        api.report(),
        api.evalReport(),
        api.audit(),
        api.assistantQuality(),
      ]);
      setCases(c);
      setScenarios(s);
      setRegressions(r);
      setCalibration(cal);
      setReport(rep);
      setEvalReport(ev);
      setAudit(au);
      setAssistant(aq);
      setDemoMode(isDemoMode());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const loadPlatform = useCallback(async () => {
    try {
      const [runs, revs, board] = await Promise.all([
        api.platformRuns(),
        api.platformReviews(),
        api.platformLeaderboard(),
      ]);
      setPlatformRuns(runs);
      setReviews(revs);
      setLeaderboard(board);
      setDemoMode(isDemoMode());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load platform data");
    }
  }, []);

  useEffect(() => {
    if (view === "platform") {
      void loadPlatform();
    }
  }, [view, loadPlatform]);

  const aqCase: AssistantCase | null =
    assistant?.cases.find((c) => c.case_id === aqCaseId) ?? null;

  const activeRun = platformRuns ? platformRuns[runKey] : null;
  const activeCase: PlatformCase | null =
    activeRun?.cases.find((c) => c.case_id === platformCaseId) ?? null;
  const caseReviews = reviews.filter(
    (r) => activeRun && r.case_id === platformCaseId && r.candidate_id === activeRun.candidate_id,
  );

  async function submitReview() {
    if (!activeRun || !activeCase) return;
    try {
      const saved = await api.submitReview({
        run_id: activeRun.run_id,
        candidate_id: activeRun.candidate_id,
        case_id: activeCase.case_id,
        verdict: reviewVerdict,
        reason: reviewReason.trim(),
        reviewer: reviewer.trim(),
        automated_verdict: activeCase.automated_verdict,
      });
      setNotice(`Review ${saved.review_id} saved for ${saved.case_id} (${saved.verdict}).`);
      setReviewReason("");
      await loadPlatform();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review save failed");
    }
  }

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
        <button
          className={view === "platform" ? "tab active" : "tab"}
          onClick={() => setView("platform")}
        >
          Platform review
        </button>
        <button
          className={view === "assistant" ? "tab active" : "tab"}
          onClick={() => setView("assistant")}
        >
          Assistant quality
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

      {view === "platform" && (
        <section>
          <h2>Evaluation platform — visit-notes synthetic benchmark</h2>
          <p className="muted">
            Baseline vs candidate over a versioned dataset of 30 fictional visit-documentation
            cases. The gate fails only on regressions that are new vs the baseline: a newly
            missing required fact or a new unsupported assertion. Automated verdicts and human
            reviews are shown separately.
          </p>
          <h3>Benchmark leaderboard</h3>
          <p className="muted">
            Ranked over the checked-in run reports: gate PASS before FAIL, then fewest new
            missing + new unsupported, then fewest candidate missing + candidate unsupported,
            then run ID.
          </p>
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Candidate</th>
                <th>Dataset</th>
                <th>Gate</th>
                <th>New missing</th>
                <th>New unsupported</th>
                <th>Cases with regression</th>
                <th>Run</th>
              </tr>
            </thead>
            <tbody>
              {leaderboard.map((row) => (
                <tr key={row.run_id}>
                  <td>{row.rank}</td>
                  <td>{row.candidate_id}</td>
                  <td>
                    {row.dataset_id} v{row.dataset_version}
                  </td>
                  <td>{badge(row.gate)}</td>
                  <td>{row.new_missing}</td>
                  <td>{row.new_unsupported}</td>
                  <td>
                    {row.cases_with_regression} of {row.cases}
                  </td>
                  <td>{row.run_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="tabs">
            {(["failing", "corrected"] as RunKey[]).map((key) => (
              <button
                key={key}
                className={runKey === key ? "tab active" : "tab"}
                onClick={() => setRunKey(key)}
              >
                {key === "failing" ? "Failing candidate" : "Corrected candidate"}
                {platformRuns ? ` — gate ${platformRuns[key].gate}` : ""}
              </button>
            ))}
          </div>
          {activeRun && (
            <>
              <div className="cards">
                <div className="card">
                  <h3>Run {activeRun.run_id}</h3>
                  <p>
                    Gate: <strong>{activeRun.gate}</strong>
                  </p>
                  <p className="muted">
                    {activeRun.baseline_id} vs {activeRun.candidate_id}
                  </p>
                </div>
                <div className="card">
                  <h3>Dataset</h3>
                  <p>
                    {activeRun.dataset_id} v{activeRun.dataset_version}
                  </p>
                  <p className="muted">Hash {activeRun.dataset_hash.slice(0, 12)}…</p>
                </div>
                <div className="card">
                  <h3>Regressions (new vs baseline)</h3>
                  <p>
                    {activeRun.aggregate.new_missing} newly missing ·{" "}
                    {activeRun.aggregate.new_unsupported} new unsupported
                  </p>
                  <p className="muted">
                    {activeRun.aggregate.cases_with_regression} of {activeRun.aggregate.cases}{" "}
                    cases regressed · rubric {activeRun.rubric_version} · scorer{" "}
                    {activeRun.scorer_version}
                  </p>
                </div>
              </div>
              <h3>Cases — click a case to trace it to its source excerpt</h3>
              <table>
                <thead>
                  <tr>
                    <th>Case</th>
                    <th>Phenomenon</th>
                    <th>Automated verdict</th>
                    <th>New missing</th>
                    <th>New unsupported</th>
                    <th>Human reviews</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRun.cases.map((c) => (
                    <tr
                      key={c.case_id}
                      className={c.automated_verdict === "FAIL" ? "drift" : undefined}
                      onClick={() => setPlatformCaseId(c.case_id)}
                    >
                      <td>{c.case_id}</td>
                      <td>{c.phenomenon}</td>
                      <td>{c.automated_verdict}</td>
                      <td>{c.new_missing.map((f) => f.fact_id).join(", ") || "—"}</td>
                      <td>{c.new_unsupported.map((f) => f.fact_id).join(", ") || "—"}</td>
                      <td>
                        {
                          reviews.filter(
                            (r) =>
                              r.case_id === c.case_id &&
                              r.candidate_id === activeRun.candidate_id,
                          ).length
                        }
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {activeRun && activeCase && (
            <div className="detail">
              <h2>
                {activeCase.case_id} — automated verdict: {activeCase.automated_verdict}
              </h2>
              <p>
                <strong>Transcript (synthetic):</strong> {activeCase.transcript}
              </p>
              {[...activeCase.new_missing, ...activeCase.new_unsupported].map((f) => (
                <div key={f.fact_id} className="finding">
                  <p>
                    <strong>Failed rubric item:</strong> {f.rubric_item} · <strong>Fact:</strong>{" "}
                    {f.fact_id} — {f.text}
                  </p>
                  {f.evidence_excerpt && (
                    <p>
                      <strong>Source excerpt:</strong> <mark>{f.evidence_excerpt}</mark>
                    </p>
                  )}
                  <p className="muted">{f.reason}</p>
                </div>
              ))}
              {activeCase.new_missing.length + activeCase.new_unsupported.length === 0 && (
                <p className="muted">No new regressions in this case vs the baseline.</p>
              )}
              <div className="compare">
                <div>
                  <h3>Baseline output ({activeRun.baseline_id})</h3>
                  <ul>
                    {activeCase.baseline_assertions.map((a) => (
                      <li key={a.fact_id}>
                        {a.fact_id} — {a.text}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3>Candidate output ({activeRun.candidate_id})</h3>
                  <ul>
                    {activeCase.candidate_assertions.map((a) => (
                      <li key={a.fact_id}>
                        {a.fact_id} — {a.text}
                      </li>
                    ))}
                  </ul>
                  {activeCase.missing.map((m) => (
                    <p key={m.fact_id} className="muted">
                      Missing: {m.fact_id} — {m.text}
                    </p>
                  ))}
                  {activeCase.unsupported.map((u) => (
                    <p key={u.fact_id} className="muted">
                      Unsupported: {u.fact_id} — {u.text}
                    </p>
                  ))}
                </div>
              </div>
              <h3>Human review (separate from the automated verdict)</h3>
              {caseReviews.length === 0 && <p className="muted">No human review recorded yet.</p>}
              {caseReviews.map((r) => (
                <p key={r.review_id}>
                  <strong>{r.review_id}</strong> — verdict: {r.verdict}
                  {r.reviewer ? ` by ${r.reviewer}` : ""} · automated verdict at review time:{" "}
                  {r.automated_verdict}
                  {r.reason ? ` · reason: ${r.reason}` : ""}
                </p>
              ))}
              <div className="intake">
                <label>
                  Your verdict
                  <select value={reviewVerdict} onChange={(e) => setReviewVerdict(e.target.value)}>
                    <option value="agree">Agree with automated verdict</option>
                    <option value="disagree">Disagree with automated verdict</option>
                    <option value="needs-follow-up">Needs follow-up</option>
                  </select>
                </label>
                <label>
                  Reviewer (optional)
                  <input
                    value={reviewer}
                    onChange={(e) => setReviewer(e.target.value)}
                    placeholder="Your name"
                  />
                </label>
                <label>
                  Reason (short)
                  <input
                    value={reviewReason}
                    onChange={(e) => setReviewReason(e.target.value)}
                    placeholder="Why do you agree or disagree?"
                  />
                </label>
                <div className="actions">
                  <button onClick={() => void submitReview()} disabled={demoMode}>
                    Save review
                  </button>
                </div>
                {demoMode && (
                  <p className="muted">
                    Reviews need the live API — start the FastAPI backend locally.
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      )}

      {view === "assistant" && (
        <section>
          <h2>Assistant quality — judge alignment &amp; citation groundedness</h2>
          <p className="muted">
            A frozen 16-case corpus of assistant answers over a fictional enterprise knowledge
            base (Northbeam Logistics). Two measurements, both computed from the text: (1) a
            deterministic local rubric judge — a stand-in for an LLM judge, <em>not</em> an LLM —
            scored against adjudicated human labels (majority vote; three-way splits broken by
            the highest-reliability rater), with every disagreement surfaced and both labels
            kept; (2) citation groundedness per claim: a claim is supported only if its numbers
            appear in the cited source and its content-token containment clears 0.45; citations
            to sources that do not exist are flagged as fabricated.
          </p>
          {assistant && (
            <>
              <div className="cards">
                <div className="card">
                  <h3>Judge vs human alignment</h3>
                  <p>
                    Agreement {assistant.alignment.exact_agreement_pct}% · kappa{" "}
                    {assistant.alignment.cohens_kappa}
                  </p>
                  <p className="muted">
                    {assistant.alignment.agreed}/{assistant.alignment.cases} cases agreed ·{" "}
                    {assistant.alignment.disagreements.length} disagreements surfaced · judge:{" "}
                    {assistant.alignment.judge}
                  </p>
                </div>
                <div className="card">
                  <h3>Citation groundedness</h3>
                  <p>
                    Mean case score {assistant.groundedness.mean_case_groundedness} · supported
                    share {assistant.groundedness.supported_share}
                  </p>
                  <p className="muted">
                    {assistant.groundedness.claims} claims:{" "}
                    {Object.entries(assistant.groundedness.verdict_counts)
                      .map(([k, v]) => `${v} ${k}`)
                      .join(" · ")}
                  </p>
                </div>
                <div className="card">
                  <h3>What the disagreements show</h3>
                  <p>
                    The judge overrates cited-but-unsupported answers and underrates
                    correct-but-uncited ones.
                  </p>
                  <p className="muted">
                    Groundedness catches the first failure; only the human raters catch a fluent
                    answer to the wrong question.
                  </p>
                </div>
              </div>
              <h3>Judge / human disagreements — both labels kept</h3>
              <table>
                <thead>
                  <tr>
                    <th>Case</th>
                    <th>Category</th>
                    <th>Judge</th>
                    <th>Human gold</th>
                    <th>Adjudication</th>
                    <th>Groundedness</th>
                  </tr>
                </thead>
                <tbody>
                  {assistant.alignment.disagreements.map((d) => {
                    const gc = assistant.cases.find((c) => c.case_id === d.case_id);
                    return (
                      <tr key={d.case_id} className="drift" onClick={() => setAqCaseId(d.case_id)}>
                        <td>{d.case_id}</td>
                        <td>{d.category}</td>
                        <td>{d.judge_label}</td>
                        <td>{d.human_gold}</td>
                        <td>{d.adjudication_rule}</td>
                        <td>{gc ? gc.groundedness : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <h3>All cases — click a case for its claims</h3>
              <table>
                <thead>
                  <tr>
                    <th>Case</th>
                    <th>Category</th>
                    <th>Judge</th>
                    <th>Raters (A/B/C)</th>
                    <th>Human gold</th>
                    <th>Agree?</th>
                    <th>Groundedness</th>
                  </tr>
                </thead>
                <tbody>
                  {assistant.cases.map((c) => (
                    <tr
                      key={c.case_id}
                      className={c.agree ? undefined : "drift"}
                      onClick={() => setAqCaseId(c.case_id)}
                    >
                      <td>{c.case_id}</td>
                      <td>{c.category}</td>
                      <td>{c.judge_label}</td>
                      <td>
                        {c.human_ratings["R-A"]}/{c.human_ratings["R-B"]}/{" "}
                        {c.human_ratings["R-C"]}
                      </td>
                      <td>{c.human_gold}</td>
                      <td>{c.agree ? "yes" : "NO"}</td>
                      <td>{c.groundedness}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {aqCase && (
            <div className="detail">
              <h2>
                {aqCase.case_id} — judge: {aqCase.judge_label} · human gold: {aqCase.human_gold}{" "}
                · groundedness {aqCase.groundedness}
              </h2>
              <p>
                <strong>Question:</strong> {aqCase.question}
              </p>
              <p>
                <strong>Answer:</strong> {aqCase.answer}
              </p>
              <p>
                <strong>Judge features:</strong> citation coverage{" "}
                {aqCase.judge_features.citation_coverage} · question overlap{" "}
                {aqCase.judge_features.question_overlap} ·{" "}
                <strong>Adjudication:</strong> {aqCase.adjudication_rule}
              </p>
              <h3>Claims</h3>
              {aqCase.claims.map((claim, i) => (
                <div key={i} className="finding">
                  <p>
                    <strong>{claim.verdict}</strong>
                    {claim.cited.length ? ` · cites ${claim.cited.join(", ")}` : " · no citation"}{" "}
                    — {claim.text}
                  </p>
                  <p className="muted">{claim.reason}</p>
                </div>
              ))}
              <h3>Sources</h3>
              {aqCase.sources.map((s) => (
                <p key={s.source_id}>
                  <strong>
                    [{s.source_id}] {s.title}:
                  </strong>{" "}
                  {s.text}
                </p>
              ))}
            </div>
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
