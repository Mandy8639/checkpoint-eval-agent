from fastapi.testclient import TestClient

from checkpoint_eval.api import app

client = TestClient(app)


def test_assistant_quality_endpoint_shape():
    data = client.get("/api/assistant-quality").json()
    assert data["alignment"]["cases"] == 16
    assert data["groundedness"]["claims"] == 30
    assert len(data["cases"]) == 16


def test_assistant_quality_alignment_numbers():
    data = client.get("/api/assistant-quality").json()
    alignment = data["alignment"]
    assert alignment["exact_agreement_pct"] == 56.25
    assert alignment["cohens_kappa"] == 0.3253
    assert len(alignment["disagreements"]) == 7
    assert "not an LLM" in alignment["judge"]


def test_assistant_quality_case_detail():
    data = client.get("/api/assistant-quality").json()
    by_id = {c["case_id"]: c for c in data["cases"]}
    aq05 = by_id["AQ-05"]
    assert aq05["judge_label"] == "good"
    assert aq05["human_gold"] == "poor"
    assert aq05["agree"] is False
    assert aq05["claims"][0]["verdict"] == "unsupported"
    aq07 = by_id["AQ-07"]
    assert aq07["claims"][1]["verdict"] == "fabricated_citation"
    aq14 = by_id["AQ-14"]
    assert aq14["adjudication_rule"].startswith("tie-break")
