import numpy as np
import pytest

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.calibration import expected_calibration_error, reliability_table
from genesis_x_validation.composition import composition_audit
from genesis_x_validation.metrics import aggregate_group_predictions, balanced_accuracy, majority_class_baseline, summarize_folds
from genesis_x_validation.quality import audit_feature_scores, check_expression_matrix, rank_scores
from genesis_x_validation.splitters import (
    all_one_group_per_class_combinations,
    assert_no_group_leakage,
    effective_sample_size,
    group_label_map,
    leave_one_group_out,
    one_group_per_class_holdout,
)

LABELS = ["a"] * 6 + ["b"] * 6 + ["c"] * 4
GROUPS = ["a1"] * 3 + ["a2"] * 3 + ["b1"] * 2 + ["b2"] * 2 + ["b3"] * 2 + ["c1"] * 2 + ["c2"] * 2


def test_one_group_per_class_holdout_keeps_every_class_and_no_leakage():
    split = one_group_per_class_holdout(LABELS, GROUPS, seed=1)
    y = np.asarray(LABELS)
    assert set(y[split.train_idx]) == set(y[split.test_idx]) == {"a", "b", "c"}
    assert len(split.heldout_groups) == 3
    assert not set(split.heldout_groups) & set(split.train_groups)


def test_all_combinations_count_is_product_of_groups_per_class():
    splits = list(all_one_group_per_class_combinations(LABELS, GROUPS))
    assert len(splits) == 2 * 3 * 2
    assert len({s.heldout_groups for s in splits}) == len(splits)


def test_leave_one_group_out_and_leakage_guard():
    splits = list(leave_one_group_out(LABELS, GROUPS))
    assert [s.heldout_groups[0] for s in splits] == sorted(set(GROUPS))
    with pytest.raises(ReadinessError, match="leakage"):
        assert_no_group_leakage(["a1", "b1"], ["b1"])


def test_conflicting_or_missing_labels_block_analysis():
    with pytest.raises(ReadinessError, match="more than one"):
        group_label_map(np.asarray(["a", "b"]), np.asarray(["d1", "d1"]))
    with pytest.raises(ReadinessError, match="missing"):
        one_group_per_class_holdout(["a", "unknown"], ["d1", "d2"])
    with pytest.raises(ReadinessError, match="two independent groups"):
        one_group_per_class_holdout(["a", "a", "b"], ["d1", "d2", "d3"])


def test_effective_sample_size_counts_groups_not_cells():
    assert effective_sample_size(GROUPS) == {"units": 16, "independent_groups": 7}


def test_metrics_baseline_and_group_aggregation():
    assert balanced_accuracy(["a", "a", "a", "b"], ["a", "a", "a", "a"]) == 0.5
    base = majority_class_baseline(["a", "a", "b"], ["a", "b"])
    assert base["predicted_label"] == "a" and base["accuracy"] == 0.5
    probs = np.asarray([[0.9, 0.1], [0.6, 0.4], [0.2, 0.8]])
    rows = aggregate_group_predictions(probs, ["d1", "d1", "d2"], ["a", "a", "b"], ["a", "b"])
    assert [r["predicted_label"] for r in rows] == ["a", "b"]
    summary = summarize_folds([0.5, 0.7, float("nan")], overlapping=True)
    assert summary["n_folds"] == 2 and "not independent" in summary["note"]


def test_calibration_of_perfectly_confident_correct_predictions():
    probs = np.asarray([[1.0, 0.0], [0.0, 1.0]])
    assert expected_calibration_error(probs, ["a", "b"], ["a", "b"]) == pytest.approx(0.0)
    assert reliability_table(probs, ["a", "b"], ["a", "b"])[0]["accuracy"] == 1.0


def test_quality_checks_find_negative_nonfinite_and_zero_rows():
    m = np.asarray([[1.0, 2.0], [0.0, 0.0], [-1.0, np.inf]])
    report = check_expression_matrix(m)
    assert report["n_negative"] == 1 and report["n_nonfinite"] == 1 and report["n_zero_library_samples"] == 1


def test_undefined_scores_rank_last_and_are_counted():
    scores = np.asarray([1.0, np.nan, np.inf, 3.0])
    assert list(rank_scores(scores)) == [2, 3, 0, 1]
    audit = audit_feature_scores(scores)
    assert audit["n_nan"] == 1 and audit["n_posinf"] == 1


def test_composition_differences_are_flagged_as_potential_confounders_only():
    cell_types = ["hep"] * 6 + ["endo"] * 0 + ["hep", "endo"] * 3
    groups = ["g1"] * 3 + ["g2"] * 3 + ["g3"] * 3 + ["g4"] * 3
    labels = ["young"] * 6 + ["old"] * 6
    report = composition_audit(cell_types, groups, labels)
    assert report["potential_confounders"]
    assert all("potential confounder" in f["interpretation"] for f in report["potential_confounders"])
