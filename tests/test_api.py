from fastapi.testclient import TestClient

from checkpoint_eval.api import app

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_scenarios_count():
    data = client.get("/api/scenarios").json()
    assert len(data) == 36
    assert all(row["synthetic"] for row in data)


def test_scenario_detail_has_transcripts():
    data = client.get("/api/scenarios/SC-01").json()
    assert data["reference"]
    assert data["checkpoints"]["a"]["checkpoint"].endswith("baseline")


def test_unknown_scenario_404():
    assert client.get("/api/scenarios/SC-99").status_code == 404


def test_calibration_endpoint():
    data = client.get("/api/calibration").json()
    assert data["scenarios"] == 36
    assert "cohens_kappa" in data


def test_report_is_draft():
    data = client.get("/api/report").json()
    assert data["status"] == "draft"
    assert data["published"] is False
    assert data["regression_count"] >= 10


def test_regressions_ranked_with_specs():
    data = client.get("/api/regressions").json()
    assert data
    assert all(row["targeted_eval_spec"] for row in data)


def test_cases_seeded_48():
    data = client.get("/api/cases").json()
    assert len(data) == 48
    assert all(not row["published"] for row in data)


def test_eval_endpoint():
    data = client.get("/api/eval").json()
    assert data["total"] == 48


def test_intake_drafts_only():
    response = client.post(
        "/api/intake",
        json={
            "request_text": "Compare checkpoints on SC-02 please.",
            "requester_id": "REQ-01",
            "scenario_id": "SC-02",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["decision"] == "PROPOSE"
    assert body["published"] is False


def test_intake_rejects_unknown_scenario():
    response = client.post(
        "/api/intake",
        json={"request_text": "x", "requester_id": "REQ-01", "scenario_id": "SC-99"},
    )
    assert response.status_code == 422


def test_publish_gate2_on_propose_case():
    response = client.post("/api/cases/CE-001/publish")
    assert response.status_code == 200
    assert response.json()["published"] is True


def test_publish_rejected_for_block_case():
    blocked = [c for c in client.get("/api/cases").json() if c["decision"] == "BLOCK"]
    assert blocked
    response = client.post(f"/api/cases/{blocked[0]['case_id']}/publish")
    assert response.status_code == 409


def test_audit_not_empty():
    assert client.get("/api/audit").json()
