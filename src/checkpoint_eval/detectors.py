"""Deterministic detector suite ($0, no model calls).

Three detectors compare a checkpoint output against the reference, and
the regression differ compares checkpoint B against checkpoint A:

- transcription: word error rate (word-level Levenshtein / reference words)
- speaker confusion: share of utterances whose speaker label differs
  from the reference at the same position
- tone drift: absolute difference in lexicon tone score versus the
  reference, where tone score is (positive - negative words) / words

Thresholds are constants of the procedure, stated here and in the README.
A regression is flagged only when a metric *worsens from A to B* past its
delta threshold — a checkpoint that is equally bad on both sides is not
a regression, and drift below the delta thresholds is reported as minor
drift, not flagged.
"""

from __future__ import annotations

POSITIVE = {"glad", "happy", "thanks", "great", "welcome", "please", "help", "right"}
NEGATIVE = {"terrible", "awful", "frustrating", "angry", "furious", "hate", "broken", "useless"}

WER_FLAG = 0.25
SPEAKER_FLAG = 0.25
TONE_FLAG = 0.12
WER_REGRESSION_DELTA = 0.18
SPEAKER_REGRESSION_DELTA = 0.40
TONE_REGRESSION_DELTA = 0.10


def _words(utterances: list[dict]) -> list[str]:
    return " ".join(u["text"] for u in utterances).split()


def word_error_rate(reference: list[dict], output: list[dict]) -> float:
    ref, hyp = _words(reference), _words(output)
    if not ref:
        return 0.0 if not hyp else 1.0
    # Word-level Levenshtein.
    prev = list(range(len(hyp) + 1))
    for i, rw in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, hw in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw))
        prev = cur
    return round(prev[len(hyp)] / len(ref), 4)


def speaker_confusion(reference: list[dict], output: list[dict]) -> float:
    total = max(len(reference), len(output))
    if total == 0:
        return 0.0
    wrong = 0
    for i in range(total):
        ref_s = reference[i]["speaker"] if i < len(reference) else None
        out_s = output[i]["speaker"] if i < len(output) else None
        if ref_s != out_s:
            wrong += 1
    return round(wrong / total, 4)


def tone_score(utterances: list[dict]) -> float:
    words = _words(utterances)
    if not words:
        return 0.0
    pos = sum(1 for w in words if w in POSITIVE)
    neg = sum(1 for w in words if w in NEGATIVE)
    return round((pos - neg) / len(words), 4)


def detect(reference: list[dict], output: list[dict]) -> dict:
    """All three detectors for one checkpoint output vs the reference."""
    wer = word_error_rate(reference, output)
    confusion = speaker_confusion(reference, output)
    drift = round(abs(tone_score(output) - tone_score(reference)), 4)
    return {
        "wer": wer,
        "speaker_confusion": confusion,
        "tone_drift": drift,
        "flags": {
            "transcription": wer > WER_FLAG,
            "speaker": confusion > SPEAKER_FLAG,
            "tone": drift > TONE_FLAG,
        },
    }


def regression_diff(scenario: dict) -> dict:
    """The differ: per-metric A and B values, deltas, and the verdict.

    ``regression`` is True exactly when at least one metric worsens from
    A to B past its delta threshold. ``severity`` ranks flagged cases;
    ``score`` is the ranking key (higher = worse regression).
    """
    reference = scenario["reference"]
    a = detect(reference, scenario["checkpoints"]["a"]["utterances"])
    b = detect(reference, scenario["checkpoints"]["b"]["utterances"])
    deltas = {
        "wer": round(b["wer"] - a["wer"], 4),
        "speaker_confusion": round(b["speaker_confusion"] - a["speaker_confusion"], 4),
        "tone_drift": round(b["tone_drift"] - a["tone_drift"], 4),
    }
    reasons = []
    if deltas["wer"] >= WER_REGRESSION_DELTA:
        reasons.append(f"WER worsened by {deltas['wer']:.2f} (A {a['wer']} -> B {b['wer']})")
    if deltas["speaker_confusion"] >= SPEAKER_REGRESSION_DELTA:
        reasons.append(
            f"speaker confusion worsened by {deltas['speaker_confusion']:.2f} "
            f"(A {a['speaker_confusion']} -> B {b['speaker_confusion']})"
        )
    if deltas["tone_drift"] >= TONE_REGRESSION_DELTA:
        reasons.append(
            f"tone drift worsened by {deltas['tone_drift']:.2f} "
            f"(A {a['tone_drift']} -> B {b['tone_drift']})"
        )
    regression = bool(reasons)
    score = round(deltas["wer"] * 2 + deltas["speaker_confusion"] + deltas["tone_drift"] * 3, 4)
    if not regression:
        severity = "none"
    elif score >= 1.4:
        severity = "critical"
    elif score >= 0.8:
        severity = "high"
    elif score >= 0.45:
        severity = "medium"
    else:
        severity = "low"
    if regression:
        outcome = "regression"
    elif (
        deltas["wer"] <= -WER_REGRESSION_DELTA
        or deltas["speaker_confusion"] <= -SPEAKER_REGRESSION_DELTA
        or deltas["tone_drift"] <= -TONE_REGRESSION_DELTA
    ):
        outcome = "improvement"
    elif all(abs(v) < 0.05 for v in deltas.values()):
        outcome = "no_change"
    else:
        outcome = "minor_drift_no_regression"
    return {
        "scenario_id": scenario["id"],
        "a": a,
        "b": b,
        "deltas": deltas,
        "regression": regression,
        "reasons": reasons,
        "severity": severity,
        "score": score,
        "outcome": outcome,
    }
