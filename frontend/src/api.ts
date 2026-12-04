export interface DetectorResult {
  wer: number;
  speaker_confusion: number;
  tone_drift: number;
  flags: { transcription: boolean; speaker: boolean; tone: boolean };
}

export interface Scenario {
  scenario_id: string;
  title: string;
  area: string;
  synthetic: boolean;
  metadata: { accent: string; noise: string; overlap_pct: number };
  human_rating: { regression: boolean; severity: string };
  a: DetectorResult;
  b: DetectorResult;
  deltas: { wer: number; speaker_confusion: number; tone_drift: number };
  regression: boolean;
  severity: string;
  score: number;
  outcome: string;
  reasons: string[];
}

export interface RegressionRow {
  scenario_id: string;
  severity: string;
  score: number;
  reasons: string[];
  targeted_eval_spec: string;
}

export interface Calibration {
  scenarios: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  exact_agreement_pct: number;
  precision: number;
  recall: number;
  cohens_kappa: number;
}

export interface DraftReport {
  status: string;
  published: boolean;
  scenarios_checked: number;
  regressions: RegressionRow[];
  regression_count: number;
  improvement_count: number;
  recommendation: string;
  recommendation_reason: string;
}

export interface CaseSummary {
  case_id: string;
  category: string;
  scenario_id: string | null;
  request_text: string;
  requester_name: string;
  decision: string;
  regression: boolean | null;
  outcome: string;
  published: boolean;
  spend_usd: number;
  gates_checked: string[];
  critic_verdict: string;
  pipeline: Array<{ stage: string; agent: string; detail: string }>;
}

export interface EvalReport {
  total: number;
  passed: number;
  failed: number;
  slices: Record<string, { total: number; passed: number }>;
  false_publishes: number;
  false_regression_flags: number;
  gates_checked: string;
  spend_usd: number;
  golden_sha256: string;
  calibration: Omit<Calibration, "scenarios"> & { scenarios: number };
}

export interface AuditEntry {
  seq: number;
  tool: string;
  case_id: string;
  detail: string;
}

export interface FactAssertion {
  fact_id: string;
  text: string;
}

export interface RequiredFact extends FactAssertion {
  evidence_excerpt: string;
}

export interface PlatformFinding {
  rubric_item: string;
  fact_id: string;
  text: string;
  evidence_excerpt: string;
  reason: string;
}

export interface PlatformCase {
  case_id: string;
  phenomenon: string;
  transcript: string;
  required_facts: RequiredFact[];
  baseline_assertions: FactAssertion[];
  candidate_assertions: FactAssertion[];
  baseline_missing: RequiredFact[];
  baseline_unsupported: FactAssertion[];
  missing: RequiredFact[];
  unsupported: FactAssertion[];
  new_missing: PlatformFinding[];
  new_unsupported: PlatformFinding[];
  automated_verdict: string;
}

export interface PlatformRun {
  run_id: string;
  dataset_id: string;
  dataset_version: string;
  dataset_hash: string;
  rubric_version: string;
  scorer_version: string;
  baseline_id: string;
  candidate_id: string;
  gate: string;
  aggregate: {
    cases: number;
    baseline_missing: number;
    baseline_unsupported: number;
    candidate_missing: number;
    candidate_unsupported: number;
    new_missing: number;
    new_unsupported: number;
    cases_with_regression: number;
  };
  cases: PlatformCase[];
}

export interface PlatformRuns {
  failing: PlatformRun;
  corrected: PlatformRun;
}

export interface PlatformLeaderboardRow {
  rank: number;
  run_id: string;
  candidate_id: string;
  baseline_id: string;
  dataset_id: string;
  dataset_version: string;
  dataset_hash: string;
  rubric_version: string;
  scorer_version: string;
  gate: string;
  new_missing: number;
  new_unsupported: number;
  candidate_missing: number;
  candidate_unsupported: number;
  cases: number;
  cases_with_regression: number;
}

export interface AssistantClaim {
  text: string;
  cited: string[];
  verdict: string;
  overlap: number;
  reason: string;
}

export interface AssistantCase {
  case_id: string;
  category: string;
  question: string;
  answer: string;
  sources: Array<{ source_id: string; title: string; text: string }>;
  judge_label: string;
  judge_features: { citation_coverage: number; question_overlap: number };
  human_ratings: Record<string, string>;
  human_gold: string;
  adjudication_rule: string;
  agree: boolean;
  groundedness: number;
  claims: AssistantClaim[];
}

export interface AssistantAlignmentRow {
  case_id: string;
  category: string;
  judge_label: string;
  human_gold: string;
  adjudication_rule: string;
  agree: boolean;
}

export interface AssistantQuality {
  alignment: {
    judge: string;
    cases: number;
    agreed: number;
    exact_agreement_pct: number;
    cohens_kappa: number;
    disagreements: AssistantAlignmentRow[];
    rater_disagreements: Array<{ case_id: string; adjudication_rule: string }>;
  };
  groundedness: {
    cases: number;
    claims: number;
    verdict_counts: Record<string, number>;
    supported_share: number;
    mean_case_groundedness: number;
  };
  cases: AssistantCase[];
}

export interface PlatformReview {
  review_id: string;
  run_id: string;
  candidate_id: string;
  case_id: string;
  verdict: string;
  reason: string;
  reviewer: string;
  automated_verdict: string;
}

// Static-demo fallback: GitHub Pages serves no backend, so a GET falls
// back to the frozen snapshot captured from the real API
// (frontend/public/snapshot/*.json). POSTs never run against the
// snapshot: intake and publish need the live backend.
let demoMode = false;
export function isDemoMode(): boolean {
  return demoMode;
}

const SNAPSHOT: Record<string, string> = {
  "/api/health": "health",
  "/api/scenarios": "scenarios",
  "/api/regressions": "regressions",
  "/api/calibration": "calibration",
  "/api/report": "report",
  "/api/cases": "cases",
  "/api/eval": "eval",
  "/api/audit": "audit",
  "/api/platform/runs": "platform_runs",
  "/api/platform/leaderboard": "platform_leaderboard",
  "/api/platform/reviews": "platform_reviews",
  "/api/assistant-quality": "assistant_quality",
};

async function get<T>(path: string): Promise<T> {
  let response: Response | null = null;
  try {
    response = await fetch(path);
  } catch {
    response = null;
  }
  if (response !== null && response.ok) {
    return response.json() as Promise<T>;
  }
  const name = SNAPSHOT[path.split("?")[0]];
  if (name) {
    const snapshot = await fetch(`${import.meta.env.BASE_URL}snapshot/${name}.json`);
    if (snapshot.ok) {
      demoMode = true;
      return snapshot.json() as Promise<T>;
    }
  }
  throw new Error(`${path} failed: no live API and no snapshot available`);
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Static demo: this action needs the live API — run the FastAPI backend locally. Nothing was published.");
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${path} failed: ${response.status} ${text}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  scenarios: () => get<Scenario[]>("/api/scenarios"),
  regressions: () => get<RegressionRow[]>("/api/regressions"),
  calibration: () => get<Calibration>("/api/calibration"),
  report: () => get<DraftReport>("/api/report"),
  cases: () => get<CaseSummary[]>("/api/cases"),
  evalReport: () => get<EvalReport>("/api/eval"),
  audit: () => get<AuditEntry[]>("/api/audit"),
  intake: (body: { request_text: string; requester_id: string; scenario_id: string }) =>
    post<CaseSummary>("/api/intake", body),
  publish: (id: string) => post<CaseSummary>(`/api/cases/${id}/publish`),
  assistantQuality: () => get<AssistantQuality>("/api/assistant-quality"),
  platformRuns: () => get<PlatformRuns>("/api/platform/runs"),
  platformLeaderboard: () => get<PlatformLeaderboardRow[]>("/api/platform/leaderboard"),
  platformReviews: () => get<PlatformReview[]>("/api/platform/reviews"),
  submitReview: (body: {
    run_id: string;
    candidate_id: string;
    case_id: string;
    verdict: string;
    reason: string;
    reviewer: string;
    automated_verdict: string;
  }) => post<PlatformReview>("/api/platform/reviews", body),
};
