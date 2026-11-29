# POC scope — checkpoint evals for a fictional voice-model customer

A plan for a real deployment, not a report of one: nothing here has been
run against a real customer or a real voice model.

## Customer (fictional)

Meridian Contact Cloud — a synthetic contact-centre platform evaluating
whether candidate checkpoint B of its fictional Meridian Voice model
family may replace baseline checkpoint A.

## Eval plan

1. Freeze a synthetic scenario corpus (reference transcript, per-checkpoint
   outputs, accent / noise / overlap metadata, frozen human ratings).
2. Run the deterministic detector suite (transcription WER, speaker
   confusion, tone drift) and the A→B regression differ.
3. Calibrate detector flags against the frozen human ratings and report
   agreement, precision, recall and Cohen's kappa.
4. Draft the checkpoint report: regressions ranked by severity, each with
   a proposed targeted eval spec, plus a draft ship / hold recommendation.
5. Gate 2: a named human approves or rejects the draft. Nothing publishes
   without that approval.

## Success criteria

- Frozen eval 48/48 with 0 false regression flags and 0 false publishes.
- Calibration agreement at or above 90% on the frozen corpus, with any
  detector/human disagreements named (here: SC-35 and SC-36).
- Every regression in the draft report carries a targeted eval spec a
  deployment engineer could run unchanged.

## Kill criteria

- Any false publish, or any regression flag the differ cannot explain
  from its per-metric deltas.
- Calibration kappa below 0.6 on a refreshed human-rating set — the
  detector thresholds would need re-derivation before further use.
