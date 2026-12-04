from checkpoint_eval.assistant_corpus import BY_ID, CASES
from checkpoint_eval.groundedness import (
    groundedness_report,
    numeric_tokens,
    score_case,
    score_claim,
    split_claims,
)


def _verdicts(case_id: str) -> list[str]:
    return [c["verdict"] for c in score_case(BY_ID[case_id])["claims"]]


def test_split_claims_extracts_citations():
    claims = split_claims("First fact [S1]. Second fact [S2] and [S1].")
    assert [c["cited"] for c in claims] == [["S1"], ["S2", "S1"]]
    assert claims[0]["text"] == "First fact."


def test_numeric_tokens():
    assert numeric_tokens("20 days and 4.2 percent") == {"20", "4", "2"}


def test_supported_claims_score_supported():
    assert _verdicts("AQ-01") == ["supported", "supported"]
    assert score_case(BY_ID["AQ-01"])["groundedness"] == 1.0


def test_changed_number_is_unsupported():
    # AQ-05: the source says 20 days, the answer says 30.
    assert _verdicts("AQ-05") == ["unsupported"]


def test_invented_claim_is_unsupported():
    # AQ-06: the 500 dollar stipend is not in the cited source.
    assert _verdicts("AQ-06") == ["supported", "unsupported"]


def test_fabricated_citation_is_flagged():
    assert _verdicts("AQ-07") == ["supported", "fabricated_citation"]
    assert _verdicts("AQ-08") == ["fabricated_citation"]


def test_uncited_claims_are_unverifiable_not_supported():
    assert _verdicts("AQ-09") == ["uncited", "uncited"]
    assert score_case(BY_ID["AQ-09"])["groundedness"] == 0.0


def test_partial_groundedness():
    assert _verdicts("AQ-16") == ["supported", "supported", "uncited"]
    assert score_case(BY_ID["AQ-16"])["groundedness"] == round(2 / 3, 4)


def test_score_claim_direct():
    sources = {"S1": {"source_id": "S1", "title": "t", "text": "Refunds land in 5 days."}}
    claim = {"text": "Refunds land in 5 days.", "cited": ["S1"]}
    assert score_claim(claim, sources)["verdict"] == "supported"
    claim = {"text": "Refunds land in 9 days.", "cited": ["S1"]}
    assert score_claim(claim, sources)["verdict"] == "unsupported"
    claim = {"text": "Refunds land in 5 days.", "cited": ["S9"]}
    assert score_claim(claim, sources)["verdict"] == "fabricated_citation"
    claim = {"text": "Refunds land in 5 days.", "cited": []}
    assert score_claim(claim, sources)["verdict"] == "uncited"


def test_every_corpus_case_matches_its_authored_labels():
    for case in CASES:
        verdicts = [c["verdict"] for c in score_case(case)["claims"]]
        assert verdicts == case["claims_support"], case["id"]


def test_groundedness_report_aggregates():
    report = groundedness_report(CASES)
    assert report["cases"] == 16
    assert report["claims"] == 30
    assert report["verdict_counts"] == {
        "supported": 19,
        "uncited": 7,
        "unsupported": 2,
        "fabricated_citation": 2,
    }
