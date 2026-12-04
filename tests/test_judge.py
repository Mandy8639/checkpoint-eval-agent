from checkpoint_eval.assistant_corpus import BY_ID, CASES
from checkpoint_eval.judge import adjudicate, alignment_report, judge_case


def test_judge_rates_grounded_answers_good():
    assert judge_case(BY_ID["AQ-01"])["label"] == "good"
    assert judge_case(BY_ID["AQ-02"])["label"] == "good"


def test_judge_rates_uncited_answers_poor():
    # The judge requires citations; correct-but-uncited scores poor.
    result = judge_case(BY_ID["AQ-09"])
    assert result["label"] == "poor"
    assert result["citation_coverage"] == 0.0


def test_judge_is_fooled_by_unsupported_content_by_design():
    # AQ-05 changes 20 days to 30: fully cited, high overlap, so the
    # surface judge says good. The groundedness scorer catches it.
    assert judge_case(BY_ID["AQ-05"])["label"] == "good"


def test_judge_underrates_terse_correct_answer():
    assert judge_case(BY_ID["AQ-11"])["label"] == "acceptable"


def test_adjudicate_majority():
    verdict = adjudicate({"R-A": "good", "R-B": "good", "R-C": "poor"})
    assert verdict["gold"] == "good"
    assert verdict["rule"] == "majority"
    assert verdict["tie_broken"] is False
    assert verdict["unanimous"] is False


def test_adjudicate_unanimous():
    verdict = adjudicate({"R-A": "poor", "R-B": "poor", "R-C": "poor"})
    assert verdict["gold"] == "poor"
    assert verdict["unanimous"] is True


def test_adjudicate_three_way_split_uses_reliability_tiebreak():
    # AQ-14: R-A good / R-B poor / R-C acceptable -> R-A (0.95) breaks it.
    verdict = adjudicate(BY_ID["AQ-14"]["human_ratings"])
    assert verdict["gold"] == "good"
    assert verdict["tie_broken"] is True
    assert "tie-break" in verdict["rule"]


def test_alignment_report_numbers():
    report = alignment_report(CASES)
    assert report["cases"] == 16
    assert report["agreed"] == 9
    assert report["exact_agreement_pct"] == 56.25
    assert report["cohens_kappa"] == 0.3253
    assert len(report["disagreements"]) == 7


def test_alignment_disagreements_keep_both_labels():
    report = alignment_report(CASES)
    by_id = {d["case_id"]: d for d in report["disagreements"]}
    assert by_id["AQ-05"]["judge_label"] == "good"
    assert by_id["AQ-05"]["human_gold"] == "poor"
    assert by_id["AQ-09"]["judge_label"] == "poor"
    assert by_id["AQ-09"]["human_gold"] == "acceptable"
    assert set(by_id) == {"AQ-05", "AQ-06", "AQ-07", "AQ-09", "AQ-10", "AQ-11", "AQ-12"}


def test_alignment_rows_keep_every_rater_label():
    report = alignment_report(CASES)
    for row in report["rows"]:
        assert set(row["human_ratings"]) == {"R-A", "R-B", "R-C"}


def test_rater_disagreements_logged():
    report = alignment_report(CASES)
    logged = {d["case_id"] for d in report["rater_disagreements"]}
    # Every case whose raters were not unanimous is logged, incl. AQ-14
    # (tie-broken) and AQ-15 (majority with one dissent).
    assert "AQ-14" in logged and "AQ-15" in logged
    assert "AQ-01" not in logged  # unanimous


def test_judge_is_labelled_as_local_heuristic():
    report = alignment_report(CASES)
    assert "not an LLM" in report["judge"]
