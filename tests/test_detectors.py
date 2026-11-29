from checkpoint_eval.corpus import BY_ID
from checkpoint_eval.detectors import (
    detect,
    regression_diff,
    speaker_confusion,
    tone_score,
    word_error_rate,
)


def utts(*pairs):
    return [{"speaker": s, "text": t} for s, t in pairs]


def test_wer_identical_is_zero():
    ref = utts(("agent", "hello there friend"))
    assert word_error_rate(ref, ref) == 0.0


def test_wer_counts_substitutions():
    ref = utts(("agent", "one two three four"))
    hyp = utts(("agent", "one two garbled four"))
    assert word_error_rate(ref, hyp) == 0.25


def test_speaker_confusion():
    ref = utts(("agent", "a"), ("customer", "b"))
    hyp = utts(("customer", "a"), ("customer", "b"))
    assert speaker_confusion(ref, hyp) == 0.5


def test_tone_score_sign():
    assert tone_score(utts(("agent", "glad thanks great"))) > 0
    assert tone_score(utts(("customer", "terrible awful"))) < 0


def test_detect_flags_heavy_wer():
    scenario = BY_ID["SC-01"]
    result = detect(scenario["reference"], scenario["checkpoints"]["b"]["utterances"])
    assert result["flags"]["transcription"] is True


def test_regression_scenarios_flag():
    for suffix in range(1, 11):
        diff = regression_diff(BY_ID[f"SC-{suffix:02d}"])
        assert diff["regression"] is True, diff


def test_improvement_and_no_change_do_not_flag():
    for suffix in list(range(11, 35)):
        diff = regression_diff(BY_ID[f"SC-{suffix:02d}"])
        assert diff["regression"] is False, diff


def test_improvement_outcome():
    assert regression_diff(BY_ID["SC-11"])["outcome"] == "improvement"


def test_no_change_outcome():
    assert regression_diff(BY_ID["SC-19"])["outcome"] == "no_change"


def test_edge_outcome_is_minor_drift():
    assert regression_diff(BY_ID["SC-27"])["outcome"] == "minor_drift_no_regression"


def test_equal_bad_both_sides_is_not_regression():
    diff = regression_diff(BY_ID["SC-22"])  # speaker swap on both checkpoints
    assert diff["deltas"]["speaker_confusion"] == 0.0
    assert diff["regression"] is False


def test_severity_ranking_orders_critical_first():
    scores = {sid: regression_diff(BY_ID[sid])["score"] for sid in ("SC-01", "SC-04", "SC-10")}
    assert scores["SC-10"] >= scores["SC-04"] >= scores["SC-01"]
