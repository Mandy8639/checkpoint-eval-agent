from fastapi.testclient import TestClient

from checkpoint_eval.api import app

client = TestClient(app)


def test_platform_leaderboard_returns_three_ranked_rows():
    response = client.get("/api/platform/leaderboard")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 3
    assert [row["rank"] for row in rows] == [1, 2, 3]


def test_platform_leaderboard_corrected_run_ranks_first():
    rows = client.get("/api/platform/leaderboard").json()
    first = rows[0]
    assert first["run_id"] == "RUN-d7156a3639f5"
    assert first["gate"] == "PASS"
    assert first["new_missing"] == 0
    assert first["new_unsupported"] == 0
    failing = next(row for row in rows if row["run_id"] == "RUN-1911a273aedc")
    assert failing["gate"] == "FAIL"
    assert failing["rank"] > first["rank"]


def test_platform_leaderboard_rows_match_run_reports():
    rows = client.get("/api/platform/leaderboard").json()
    by_run_id = {row["run_id"]: row for row in rows}

    corrected = by_run_id["RUN-d7156a3639f5"]
    assert corrected["dataset_id"] == "visit-notes"
    assert corrected["dataset_version"] == "1.0.0"
    assert corrected["dataset_hash"].startswith("ce66524a2544")
    assert corrected["candidate_missing"] == 0
    assert corrected["candidate_unsupported"] == 0
    assert corrected["cases"] == 30
    assert corrected["cases_with_regression"] == 0

    failing = by_run_id["RUN-1911a273aedc"]
    assert failing["dataset_hash"].startswith("ce66524a2544")
    assert failing["new_missing"] == 1
    assert failing["new_unsupported"] == 1
    assert failing["candidate_missing"] == 1
    assert failing["candidate_unsupported"] == 1
    assert failing["cases"] == 30
    assert failing["cases_with_regression"] == 2

    # The two other rows' fields must agree with the live run reports.
    runs = client.get("/api/platform/runs").json()
    for report in runs.values():
        row = by_run_id[report["run_id"]]
        assert row["candidate_id"] == report["candidate_id"]
        assert row["baseline_id"] == report["baseline_id"]
        assert row["dataset_hash"] == report["dataset_hash"]
        assert row["rubric_version"] == report["rubric_version"]
        assert row["scorer_version"] == report["scorer_version"]
        assert row["gate"] == report["gate"]
        assert row["new_missing"] == report["aggregate"]["new_missing"]
        assert row["new_unsupported"] == report["aggregate"]["new_unsupported"]
        assert row["candidate_missing"] == report["aggregate"]["candidate_missing"]
        assert row["candidate_unsupported"] == report["aggregate"]["candidate_unsupported"]
        assert row["cases"] == report["aggregate"]["cases"]
        assert row["cases_with_regression"] == report["aggregate"]["cases_with_regression"]


def test_platform_leaderboard_sql_run_row():
    rows = client.get("/api/platform/leaderboard").json()
    sql = next(row for row in rows if row["dataset_id"] == "text-to-sql-mini")
    assert sql["gate"] == "FAIL"
    assert sql["new_missing"] == 1
    assert sql["new_unsupported"] == 0
    assert sql["cases"] == 5
    assert sql["cases_with_regression"] == 1


def test_platform_leaderboard_ranking_is_deterministic():
    first = client.get("/api/platform/leaderboard").json()
    second = client.get("/api/platform/leaderboard").json()
    assert first == second
    # PASS before FAIL, then new regressions ascending, then run_id.
    keys = [
        (
            0 if row["gate"] == "PASS" else 1,
            row["new_missing"] + row["new_unsupported"],
            row["candidate_missing"] + row["candidate_unsupported"],
            row["run_id"],
        )
        for row in first
    ]
    assert keys == sorted(keys)
