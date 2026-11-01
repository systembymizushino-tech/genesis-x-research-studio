"""Leakage tests: held-out donors must not influence any fitted transform."""
import numpy as np
from scipy import sparse

from genesis_x_validation.splitters import all_one_group_per_class_combinations, one_group_per_class_holdout
from modules.domain_02_age_x.model import train_stage_classifier
from tests.support import synthetic_counts


def test_fitted_pipeline_is_identical_when_heldout_donors_change():
    X, labels, donors, _, genes = synthetic_counts()
    split = one_group_per_class_holdout(labels, donors, seed=5)
    rng = np.random.default_rng(0)
    X_perturbed = X.copy()
    X_perturbed[split.test_idx] = rng.poisson(50, size=X_perturbed[split.test_idx].shape)
    kwargs = dict(task="t", label_column="l", dataset_ref={}, max_features=10, seed=5)
    a, _, _ = train_stage_classifier(sparse.csr_matrix(X), labels, donors, genes, **kwargs)
    b, _, _ = train_stage_classifier(sparse.csr_matrix(X_perturbed), labels, donors, genes, **kwargs)
    assert a["feature_names"] == b["feature_names"]
    np.testing.assert_allclose(a["scaler"].scale_, b["scaler"].scale_)
    np.testing.assert_allclose(a["classifier"].coef_, b["classifier"].coef_)


def test_every_combination_split_is_group_disjoint():
    _, labels, donors, _, _ = synthetic_counts(cells_per_donor=3)
    d = np.asarray(donors)
    for split in all_one_group_per_class_combinations(labels, donors):
        assert not set(d[split.train_idx]) & set(d[split.test_idx])
        assert set(d[split.test_idx]) == set(split.heldout_groups)
