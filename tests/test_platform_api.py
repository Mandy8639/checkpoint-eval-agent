import pytest
from fastapi.testclient import TestClient

from checkpoint_eval.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _tmp_review_store(tmp_path, monkeypatch):
    monkeypatch.setenv("CHECKPOINT_REVIEW_STORE", str(tmp_path / "reviews.json"))


def test_platform_runs_shape():
    data = client.get("/api/platform/runs").json()
    assert set(data) == {"failing", "corrected"}
    failing = data["failing"]
    assert failing["gate"] == "FAIL"
    assert failing["dataset_id"] == "visit-notes"
    assert failing["dataset_version"] == "1.0.0"
    assert len(failing["cases"]) == 30
    assert data["corrected"]["gate"] == "PASS"


def test_platform_run_failing_case_detail_traces_to_excerpt():
    data = client.get("/api/platform/runs/failing").json()
    case = next(c for c in data["cases"] if c["case_id"] == "VD-07")
    assert case["automated_verdict"] == "FAIL"
    assert case["transcript"]
    assert case["baseline_assertions"] and case["candidate_assertions"]
    finding = case["new_missing"][0]
    assert finding["fact_id"] == "VD-07-F2"
    assert finding["rubric_item"] == "missing_fact"
    assert finding["evidence_excerpt"] in case["transcript"]


def test_platform_review_round_trip():
    payload = {
        "run_id": "RUN-test",
        "candidate_id": "visit-notes-candidate-v2",
        "case_id": "VD-07",
        "verdict": "agree",
        "reason": "Follow-up fact is missing; excerpt confirms it was stated.",
        "reviewer": "Test Reviewer",
        "automated_verdict": "FAIL",
    }
    created = client.post("/api/platform/reviews", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["review_id"] == "RV-001"
    assert body["verdict"] == "agree"
    assert body["automated_verdict"] == "FAIL"  # kept separate from human verdict

    listed = client.get("/api/platform/reviews").json()
    assert len(listed) == 1 and listed[0]["case_id"] == "VD-07"
    filtered = client.get("/api/platform/reviews", params={"case_id": "VD-07"}).json()
    assert len(filtered) == 1
    empty = client.get("/api/platform/reviews", params={"case_id": "VD-01"}).json()
    assert empty == []


def test_platform_review_rejects_bad_verdict_and_case():
    bad = client.post(
        "/api/platform/reviews",
        json={"case_id": "VD-07", "verdict": "whatever"},
    )
    assert bad.status_code == 422
    bad_case = client.post(
        "/api/platform/reviews",
        json={"case_id": "VD-99", "verdict": "agree"},
    )
    assert bad_case.status_code == 422
