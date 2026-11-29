from checkpoint_eval.corpus import BY_ID, SCENARIOS


def test_corpus_size_and_ids():
    assert len(SCENARIOS) == 36
    assert SCENARIOS[0]["id"] == "SC-01"
    assert SCENARIOS[-1]["id"] == "SC-36"


def test_every_scenario_is_synthetic_with_both_checkpoints():
    for scenario in SCENARIOS:
        assert scenario["synthetic"] is True
        assert scenario["human_rating"]["synthetic"] is True
        assert set(scenario["checkpoints"]) == {"a", "b"}
        meta = scenario["checkpoints"]["b"]["metadata"]
        assert {"accent", "noise", "overlap_pct"} <= set(meta)


def test_human_regression_count():
    flagged = [s["id"] for s in SCENARIOS if s["human_rating"]["regression"]]
    assert len(flagged) == 11  # SC-01..SC-10 plus calibration-only SC-35
    assert "SC-35" in flagged


def test_by_id_lookup():
    assert BY_ID["SC-20"]["id"] == "SC-20"
