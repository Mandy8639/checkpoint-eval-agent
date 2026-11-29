from checkpoint_eval.calibration import calibrate


def test_calibration_counts_add_up():
    result = calibrate()
    total = result["tp"] + result["fp"] + result["fn"] + result["tn"]
    assert total == result["scenarios"] == 36


def test_calibration_agreement_is_computed():
    result = calibrate()
    expected = round((result["tp"] + result["tn"]) / 36 * 100, 2)
    assert result["exact_agreement_pct"] == expected


def test_calibration_has_one_fp_and_one_fn_by_design():
    result = calibrate()
    assert result["fp"] == 1  # SC-36: detector flags, human does not
    assert result["fn"] == 1  # SC-35: human flags, detector does not


def test_kappa_in_range():
    result = calibrate()
    assert 0.0 < result["cohens_kappa"] <= 1.0


def test_precision_recall_match_counts():
    result = calibrate()
    assert result["precision"] == round(result["tp"] / (result["tp"] + result["fp"]), 4)
    assert result["recall"] == round(result["tp"] / (result["tp"] + result["fn"]), 4)
