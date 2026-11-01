"""AGE-X behaviour on synthetic data with a planted signal (software tests, not biological evidence)."""
import numpy as np
import pytest
from scipy import sparse

from genesis_x_core.errors import ReadinessError
from modules.domain_02_age_x.evaluation import evaluate_all_donor_splits, gene_stability_audit, pseudobulk, pseudobulk_leave_one_donor_out
from modules.domain_02_age_x.model import load_artifact, log1p_cpm, predict_matrix, predict_normalized_expression, save_artifact, train_stage_classifier
from tests.support import synthetic_counts


@pytest.fixture(scope="module")
def data():
    X, labels, donors, cell_types, genes = synthetic_counts()
    return sparse.csr_matrix(X), labels, donors, cell_types, genes


def _train(data, **kw):
    X, labels, donors, _, genes = data
    return train_stage_classifier(X, labels, donors, genes, task="aging_stage", label_column="development_stage", dataset_ref={"test": True}, max_features=10, seed=3, **kw)


def test_log1p_cpm_rejects_bad_input_and_is_finite():
    out = log1p_cpm(sparse.csr_matrix([[1, 3], [2, 2]], dtype=float))
    assert np.isfinite(out.data).all() and (out.data >= 0).all()
    with pytest.raises(ReadinessError, match="zero total"):
        log1p_cpm(sparse.csr_matrix([[0, 0], [1, 2]], dtype=float))
    with pytest.raises(ReadinessError):
        log1p_cpm(np.asarray([[1.0, -1.0]]))


def test_training_recovers_planted_signal_and_beats_baseline(data):
    artifact, report, cells = _train(data)
    assert report["donor_level_metrics"]["accuracy"] == 1.0
    assert report["donor_level_metrics"]["accuracy"] > report["baseline"]["accuracy"]
    assert set(artifact["feature_names"]) >= {f"Gene{i}" for i in range(6)}
    assert len(report["heldout_donors"]) == 3 and len(cells) == 75
    assert any("not biological age" in item for item in report["limitations"])


def test_artifact_round_trip_and_inference_contract(tmp_path, data):
    artifact, _, _ = _train(data)
    path = save_artifact(artifact, tmp_path / "m.joblib")
    with pytest.raises(FileExistsError):
        save_artifact(artifact, path)
    loaded = load_artifact(path)
    X, _, _, _, genes = data
    by_matrix = predict_matrix(loaded, X[:3], genes)
    assert by_matrix["n_samples"] == 3
    row = log1p_cpm(X[:1]).toarray().ravel()
    expression = {g: float(row[genes.index(g)]) for g in loaded["feature_names"]}
    single = predict_normalized_expression(loaded, expression)
    assert single["label"] == by_matrix["predicted_labels"][0]
    assert abs(sum(single["probabilities"].values()) - 1) < 1e-9
    with pytest.raises(ReadinessError, match="missing"):
        predict_normalized_expression(loaded, {})


def test_too_few_donors_or_duplicate_genes_block_training(data):
    X, labels, donors, _, genes = data
    with pytest.raises(ReadinessError, match="not unique"):
        train_stage_classifier(X, labels, donors, ["G"] * len(genes), task="t", label_column="l", dataset_ref={})
    one_donor_per_class = [lab for lab in labels]
    with pytest.raises(ReadinessError):
        train_stage_classifier(X, labels, one_donor_per_class, genes, task="t", label_column="l", dataset_ref={})


def test_all_donor_splits_reports_overlapping_folds(data):
    X, labels, donors, _, genes = data
    out = evaluate_all_donor_splits(X, labels, donors, genes, cell_ids=[str(i) for i in range(len(labels))], max_features=10)
    assert out["report"]["protocol"]["folds"] == 4 * 3 * 2
    assert "not independent" in out["report"]["donor_level_fold_metrics"]["accuracy"]["note"]
    assert out["report"]["donor_level_fold_metrics"]["accuracy"]["mean"] == 1.0


def test_pseudobulk_and_gene_stability(data):
    X, labels, donors, cell_types, genes = data
    bulk = pseudobulk(X, labels, donors, cell_types, cell_type="Hepatocyte")
    assert len(bulk["donors"]) == 9 and bulk["profiles"].shape == (9, len(genes))
    loo = pseudobulk_leave_one_donor_out(bulk["profiles"], bulk["labels"], bulk["donors"], genes, max_features=10)
    assert loo["metrics"]["accuracy"] >= 7 / 9
    audit = gene_stability_audit(bulk["profiles"], bulk["labels"], bulk["donors"], genes, top_k=10)
    stable = {r["gene"] for r in audit["frequency"] if r["selected_folds"] == audit["summary"]["n_folds"]}
    assert {f"Gene{i}" for i in range(6)} <= stable
    with pytest.raises(ReadinessError, match="No cells"):
        pseudobulk(X, labels, donors, cell_types, cell_type="neuron")
