# Evaluation platform

Checkpoint Eval Agent also ships a small, reusable evaluation platform
for comparing AI model or prompt versions. It answers one question: **did
the candidate introduce a regression, and can a reviewer trace that
decision to the exact case and source evidence?**

## The synthetic benchmark

`platform_data/visit_notes_v1.json` is a **synthetic benchmark**: 30
entirely fictional visit-documentation cases (`VD-01`…`VD-30`). Each case
has a short synthetic transcript, the required facts a faithful draft
note must preserve, and for every fact a verbatim transcript excerpt that
supports it. Cases include corrected statements (the transcript corrects
an earlier value; the corrected value is the required fact),
omission-prone facts, and cases designed to attract unsupported
additions. The task is fidelity to the transcript only — nothing else is
scored.

The dataset is registered as `visit-notes` version `1.0.0` with a sha256
content hash over the canonical JSON of its cases. Loading verifies the
hash; the registry refuses to register different content under an
existing `(dataset_id, version)` — changed cases or labels require a new
version.

## Runner, scorer and gate

Outputs are checked-in fixtures of structured fact assertions
(`platform_data/fixtures/`): `baseline.json`,
`candidate_failing.json`, `candidate_corrected.json`. Each maps a case ID
to `{"assertions": [{"fact_id", "text"}]}`.

The scorer (`platform_scorer.py`, scorer `fact-assertions-1.0.0`, rubric
`visit-fidelity-1.0.0`) scores, per case:

- **missing facts** — required fact_ids the output did not assert;
- **unsupported assertions** — asserted fact_ids that are not required
  facts of the case.

The two are always reported separately. The **release gate** fails a
candidate iff it introduces a regression *relative to the baseline*: a
newly missing required fact or a new unsupported assertion. Every run
records the dataset ID, version and hash, the rubric and scorer
versions, and the baseline and candidate IDs, and writes a
machine-readable JSON report with per-case findings (case ID, failed
rubric item, evidence excerpt, reason) and aggregate metrics. Reports
are deterministic: same inputs, byte-identical report.

### What the scorer measures — and its limitations

The scorer measures exact `fact_id` coverage of structured assertions.
It does **not** judge paraphrases, synonyms or free-form prose: a draft
note that states a fact in different words, without the matching
structured assertion, still counts as missing, and an assertion with a
known fact_id counts as supported even if its text is worded oddly.
Fixtures are therefore a stand-in for a model's structured output, not
raw notes. Extending the scorer (e.g. an entailment check over free-form
text) is future work; the registry, runner and gate would not change.

### Planted regression

`candidate_failing.json` deliberately omits required fact `VD-07-F2`
("Follow-up visit in two weeks to recheck the ear") in case `VD-07`,
which the baseline preserved — evidence excerpt: *"come back for a
follow-up visit in two weeks so we can recheck the ear"* — and adds one
unsupported assertion `VD-12-F99` in case `VD-12`.
`candidate_corrected.json` is the same candidate with the omission fixed
and no new unsupported assertions, so it passes.

## CLI

```bash
.venv/bin/python -m checkpoint_eval.platform_cli compare \
  --dataset platform_data/visit_notes_v1.json \
  --baseline platform_data/fixtures/baseline.json \
  --candidate platform_data/fixtures/candidate_failing.json \
  --out platform_data/reports/report-failing.json
```

Exit codes: `0` gate PASS, `1` quality regression, `2` invalid or
incomplete run (missing file, hash mismatch, unknown case, malformed
fixture).

## Review dashboard and API

- `GET /api/platform/runs` — both run reports (`failing`, `corrected`);
  also `GET /api/platform/runs/failing` and `/runs/corrected`.
- `GET /api/platform/leaderboard` — the benchmark leaderboard rows
  described below.
- `POST /api/platform/reviews` `{run_id, candidate_id, case_id, verdict,
  reason, reviewer, automated_verdict}` with verdict one of `agree`,
  `disagree`, `needs-follow-up`; `GET /api/platform/reviews` (optional
  `?case_id=`) reads them back.
- Reviews persist to a local JSON store (env `CHECKPOINT_REVIEW_STORE`,
  default `platform_data/reviews.local.json`, gitignored). Automated
  verdicts and human verdicts are stored and displayed separately.

## Benchmark leaderboard

The **Platform review** tab also shows a benchmark leaderboard
(`GET /api/platform/leaderboard`) ranking the checked-in run reports:
the visit-notes failing and corrected runs and the text-to-sql run.
Each row carries the run, candidate and baseline IDs, the dataset ID,
version and hash, the rubric and scorer versions, the gate, the new
missing / new unsupported counts, the candidate's total missing /
unsupported counts, and the cases-with-regression count — every value
taken from the run report itself. Ranking is deterministic: gate PASS
before FAIL, then `(new_missing + new_unsupported)` ascending, then
`(candidate_missing + candidate_unsupported)` ascending, then `run_id`
ascending as the tiebreak. Honest limit: the leaderboard ranks these
checked-in local run reports only — it is not an A/B testing or
experimentation system, and it says nothing about runs that were never
recorded here.

In the dashboard, open the **Platform review** tab: pick the failing or
corrected run, click a case (start with `VD-07`) to see the transcript,
the highlighted source excerpt, baseline vs candidate outputs side by
side, the failed rubric item and the automated verdict — then record a
human verdict with a short reason and reopen the case to see it.

## Second workload: Text-to-SQL adapter

`platform_data/text_to_sql_v1.json` is a 5-case synthetic mini dataset
(`TS-01`…`TS-05`: a natural-language question plus schema context, with
required facts naming the tables/columns/filters a correct query must
use) with fixtures `sql_baseline.json` / `sql_candidate.json`. It runs
through the same registry, scorer, runner and CLI unchanged — the
candidate drops `TS-03-F2` (group-by category) and fails the gate.
