import pytest

from checkpoint_eval.platform_dataset import load_dataset
from checkpoint_eval.platform_scorer import FixtureError, score_case, validate_fixture

from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "platform_data"


def _case(case_id="VD-07"):
    dataset = load_dataset(DATA / "visit_notes_v1.json")
    return dataset.case(case_id)


def test_missing_scored_separately():
    case = _case()
    assertions = [
        {"fact_id": f["fact_id"], "text": f["text"]}
        for f in case["required_facts"]
        if f["fact_id"] != "VD-07-F2"
    ]
    result = score_case(case, assertions)
    assert [m["fact_id"] for m in result["missing"]] == ["VD-07-F2"]
    assert result["missing"][0]["evidence_excerpt"] == (
        "come back for a follow-up visit in two weeks so we can recheck the ear"
    )
    assert result["unsupported"] == []


def test_unsupported_scored_separately():
    case = _case("VD-12")
    assertions = [{"fact_id": f["fact_id"], "text": f["text"]} for f in case["required_facts"]]
    assertions.append({"fact_id": "VD-12-F99", "text": "Prescribed a steroid cream"})
    result = score_case(case, assertions)
    assert result["missing"] == []
    assert [u["fact_id"] for u in result["unsupported"]] == ["VD-12-F99"]


def test_perfect_output_scores_clean():
    case = _case("VD-01")
    assertions = [{"fact_id": f["fact_id"], "text": f["text"]} for f in case["required_facts"]]
    result = score_case(case, assertions)
    assert result["missing"] == [] and result["unsupported"] == []


def test_fixture_validation_rejects_unknown_case():
    dataset = load_dataset(DATA / "visit_notes_v1.json")
    fixture = {"model_id": "m", "outputs": {"VD-99": {"assertions": []}}}
    with pytest.raises(FixtureError, match="unknown case"):
        validate_fixture(fixture, dataset)


def test_fixture_validation_rejects_malformed():
    dataset = load_dataset(DATA / "visit_notes_v1.json")
    with pytest.raises(FixtureError):
        validate_fixture({"outputs": {"VD-01": {"assertions": []}}}, dataset)
    with pytest.raises(FixtureError):
        validate_fixture(
            {"model_id": "m", "outputs": {"VD-01": {"assertions": [{"text": "x"}]}}},
            dataset,
        )
