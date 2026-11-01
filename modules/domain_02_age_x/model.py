"""AGE-X age-stage classifier: normalization, a leakage-safe pipeline, artifacts, inference.

Ported from the pre-rebuild ``genesis_x_aging_prediction`` package (v1/v2
protocols). Every transform (variance filter, feature selection, scaling) is
fitted on training donors only.
"""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from genesis_x_core.errors import ReadinessError
from genesis_x_data.harmonization import normalize_gene_names
from genesis_x_validation.calibration import expected_calibration_error
from genesis_x_validation.metrics import aggregate_group_predictions, classification_summary, majority_class_baseline
from genesis_x_validation.quality import audit_feature_scores
from genesis_x_validation.splitters import one_group_per_class_holdout, validate_labels_and_groups
from modules.domain_02_age_x import STANDARD_LIMITATIONS

ARTIFACT_FORMAT_VERSION = 2
SUPPORTED_FORMATS = {1, 2}
EXPRESSION_SCALE = "log1p_cpm"
NORMALIZATION = "row counts-per-million followed by natural log1p"


def log1p_cpm(X: Any) -> Any:
    """Raw non-negative counts -> log1p(CPM). Do not pass already-normalized data."""
    if sparse.issparse(X):
        matrix = X.tocsr().astype(np.float32, copy=True)
        if matrix.data.size and (not np.isfinite(matrix.data).all() or (matrix.data < 0).any()):
            raise ReadinessError("Expression matrix must contain finite, non-negative counts.")
        totals = np.asarray(matrix.sum(axis=1)).ravel()
        if (totals <= 0).any():
            raise ReadinessError("At least one sample has zero total expression.")
        matrix = sparse.diags(1_000_000.0 / totals).dot(matrix).tocsr()
        matrix.data = np.log1p(matrix.data)
        return matrix
    matrix = np.asarray(X, dtype=np.float64)
    if matrix.ndim != 2 or not np.isfinite(matrix).all() or (matrix < 0).any():
        raise ReadinessError("Expression matrix must be a finite, non-negative 2D matrix.")
    totals = matrix.sum(axis=1)
    if (totals <= 0).any():
        raise ReadinessError("At least one sample has zero total expression.")
    return np.log1p(matrix * (1_000_000.0 / totals[:, None]))


def fit_pipeline(Xn_train: Any, y_train: np.ndarray, names: Sequence[str], *, max_features: int, seed: int, center: bool = False) -> dict[str, Any]:
    """Variance filter -> SelectKBest(F) -> StandardScaler -> LogisticRegression, all on training data."""
    variance_filter = VarianceThreshold(threshold=0.0)
    Xv = variance_filter.fit_transform(Xn_train)
    names_v = [n for n, keep in zip(names, variance_filter.get_support(), strict=True) if keep]
    if len(names_v) < 2:
        raise ReadinessError("Fewer than two non-constant genes in the training data.")
    selector = SelectKBest(score_func=f_classif, k=min(int(max_features), len(names_v)))
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", RuntimeWarning)
        Xs = selector.fit_transform(Xv, y_train)
    selected = [n for n, keep in zip(names_v, selector.get_support(), strict=True) if keep]
    if center and sparse.issparse(Xs):
        Xs = Xs.toarray()
    scaler = StandardScaler(with_mean=center)
    Xz = scaler.fit_transform(Xs)
    classifier = LogisticRegression(max_iter=3000, class_weight="balanced", random_state=seed, solver="lbfgs")
    classifier.fit(Xz, y_train)
    return {
        "variance_filter": variance_filter,
        "selector": selector,
        "scaler": scaler,
        "classifier": classifier,
        "feature_names": selected,
        "n_nonconstant": len(names_v),
        "score_audit": audit_feature_scores(selector.scores_) | {"runtime_warnings": len(caught)},
    }


def pipeline_transform(pipeline: dict[str, Any], Xn: Any) -> Any:
    Xs = pipeline["selector"].transform(pipeline["variance_filter"].transform(Xn))
    if pipeline["scaler"].with_mean and sparse.issparse(Xs):
        Xs = Xs.toarray()
    return pipeline["scaler"].transform(Xs)


def train_stage_classifier(
    X: Any,
    labels: Sequence[object],
    groups: Sequence[object],
    feature_names: Sequence[object],
    *,
    task: str,
    label_column: str,
    dataset_ref: dict[str, Any],
    cell_ids: Sequence[str] | None = None,
    max_features: int = 500,
    seed: int = 42,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Fit on training donors, evaluate on one held-out donor per class.

    Returns (artifact, report, held-out cell predictions). The artifact is the
    model that was evaluated (fitted on training donors only).
    """
    names = normalize_gene_names(feature_names)
    if X.shape[1] != len(names):
        raise ReadinessError("Feature count does not match the number of gene names.")
    if X.shape[0] != len(labels):
        raise ReadinessError("Sample count does not match the number of labels.")
    if max_features < 2:
        raise ReadinessError("max_features must be at least 2.")
    y, g = validate_labels_and_groups(labels, groups)
    if len(set(g)) < 4:
        raise ReadinessError("At least four independent donors are required.")
    split = one_group_per_class_holdout(y, g, seed=seed)
    Xn = log1p_cpm(X)
    pipe = fit_pipeline(Xn[split.train_idx], y[split.train_idx], names, max_features=max_features, seed=seed)
    Xte = pipeline_transform(pipe, Xn[split.test_idx])
    clf = pipe["classifier"]
    classes = [str(c) for c in clf.classes_]
    pred = clf.predict(Xte).astype(str)
    probs = clf.predict_proba(Xte)
    y_test, g_test = y[split.test_idx], g[split.test_idx]

    donor_rows = aggregate_group_predictions(probs, g_test, y_test, classes)
    donor_true = [r["observed_label"] for r in donor_rows if r["predicted_label"]]
    donor_pred = [r["predicted_label"] for r in donor_rows if r["predicted_label"]]
    train_donor_labels = sorted({(str(d), str(lbl)) for d, lbl in zip(g[split.train_idx], y[split.train_idx], strict=True)})
    report = {
        "status": "completed_donor_heldout_evaluation",
        "task": task,
        "protocol": "one held-out donor per class; variance filtering, feature selection and scaling fitted on training donors only",
        "dataset": dataset_ref,
        "n_cells": int(len(y)),
        "n_donors": int(len(set(g))),
        "train_donors": list(split.train_groups),
        "heldout_donors": list(split.heldout_groups),
        "classes": classes,
        "features": {"available": len(names), "nonconstant_in_training": pipe["n_nonconstant"], "selected": len(pipe["feature_names"]), "score_audit": pipe["score_audit"]},
        "cell_level_metrics": classification_summary(y_test, pred, unit="cell"),
        "donor_level_metrics": classification_summary(donor_true, donor_pred, unit="donor") | {"note": "Each held-out donor counts once; very uncertain with few donors."},
        "baseline": majority_class_baseline([lbl for _, lbl in train_donor_labels], donor_true) | {"unit": "donor"},
        "calibration": {"expected_calibration_error_cell_level": expected_calibration_error(probs, y_test, classes)},
        "donor_predictions": donor_rows,
        "seed": seed,
        "limitations": [*STANDARD_LIMITATIONS, "Only one held-out donor split is evaluated; use the all-donor-splits workflow for the spread across splits."],
    }
    artifact = {
        "format_version": ARTIFACT_FORMAT_VERSION,
        "task": task,
        "label_column": label_column,
        "expression_scale": EXPRESSION_SCALE,
        "normalization": NORMALIZATION,
        "feature_names": pipe["feature_names"],
        "variance_filter": pipe["variance_filter"],
        "selector": pipe["selector"],
        "scaler": pipe["scaler"],
        "classifier": clf,
        "classes": classes,
        "training": {
            "dataset": dataset_ref,
            "train_donors": list(split.train_groups),
            "heldout_donors": list(split.heldout_groups),
            "n_samples": int(len(y)),
            "n_features_available": len(names),
            "n_features_selected": len(pipe["feature_names"]),
            "seed": seed,
        },
    }
    ids = list(cell_ids) if cell_ids is not None else [str(i) for i in range(len(y))]
    cell_rows = [
        {"sample_id": ids[i], "donor_id": str(g_test[j]), "observed_label": str(y_test[j]), "predicted_label": str(pred[j]), **{f"probability_{c}": float(probs[j, k]) for k, c in enumerate(classes)}}
        for j, i in enumerate(split.test_idx)
    ]
    return artifact, report, cell_rows


def save_artifact(artifact: dict[str, Any], path: str | Path, *, overwrite: bool = False) -> Path:
    destination = Path(path).expanduser().resolve()
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Model artifact already exists: {destination.name}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".tmp")
    joblib.dump(artifact, tmp)
    tmp.replace(destination)
    return destination


def load_artifact(path: str | Path) -> dict[str, Any]:
    """Load a v1 or v2 artifact. Only call on checksum-verified paths (see genesis_x_models)."""
    model_path = Path(path).expanduser().resolve()
    if not model_path.is_file():
        raise FileNotFoundError(f"Model artifact not found: {model_path.name}")
    artifact = joblib.load(model_path)
    if artifact.get("format_version") not in SUPPORTED_FORMATS:
        raise ReadinessError("Unsupported model artifact format version.")
    required = {"feature_names", "scaler", "classifier", "classes", "task", "expression_scale"}
    missing = required.difference(artifact)
    if missing:
        raise ReadinessError(f"Model artifact is missing fields: {sorted(missing)}")
    return artifact


def predict_normalized_expression(artifact: dict[str, Any], expression: dict[str, float]) -> dict[str, Any]:
    """Predict from gene -> log1p(CPM) values for exactly the model's selected genes."""
    if artifact.get("expression_scale") != EXPRESSION_SCALE:
        raise ReadinessError("Model expects expression scale log1p_cpm.")
    feature_names = artifact["feature_names"]
    missing = [gene for gene in feature_names if gene not in expression]
    if missing:
        overlap = 1.0 - len(missing) / max(1, len(feature_names))
        raise ReadinessError(
            f"Input is missing {len(missing)} of {len(feature_names)} required model features (overlap={overlap:.1%}).",
            details={"missing_examples": missing[:10]},
        )
    values = np.asarray([[float(expression[gene]) for gene in feature_names]], dtype=np.float64)
    if not np.isfinite(values).all():
        raise ReadinessError("Expression values must all be finite numbers.")
    probabilities = artifact["classifier"].predict_proba(artifact["scaler"].transform(values))[0]
    classes = [str(c) for c in artifact["classifier"].classes_]
    top = int(np.argmax(probabilities))
    return {
        "label": classes[top],
        "probabilities": {c: float(probabilities[i]) for i, c in enumerate(classes)},
        "top_probability": float(probabilities[top]),
        "classes": classes,
        "expression_scale": EXPRESSION_SCALE,
    }


def predict_matrix(artifact: dict[str, Any], X: Any, feature_names: Sequence[object], *, input_scale: str = "raw_counts") -> dict[str, Any]:
    names = normalize_gene_names(feature_names)
    if X.shape[1] != len(names):
        raise ReadinessError("Feature count does not match the supplied gene identifiers.")
    lookup = {name: i for i, name in enumerate(names)}
    required = artifact["feature_names"]
    missing = [gene for gene in required if gene not in lookup]
    if missing:
        raise ReadinessError(f"Input is missing {len(missing)} of {len(required)} required model genes.", details={"missing_examples": missing[:10]})
    if input_scale == "raw_counts":
        matrix = log1p_cpm(X)
    elif input_scale == EXPRESSION_SCALE:
        matrix = X.tocsr().astype(np.float64) if sparse.issparse(X) else np.asarray(X, dtype=np.float64)
    else:
        raise ReadinessError(f"Unsupported input_scale '{input_scale}'.")
    selected = matrix[:, [lookup[g] for g in required]]
    scaled = artifact["scaler"].transform(selected)
    clf = artifact["classifier"]
    probs = clf.predict_proba(scaled)
    classes = [str(c) for c in clf.classes_]
    return {
        "predicted_labels": [classes[int(i)] for i in probs.argmax(axis=1)],
        "class_probabilities": [{c: float(row[k]) for k, c in enumerate(classes)} for row in probs],
        "classes": classes,
        "n_samples": int(matrix.shape[0]),
        "expression_scale": EXPRESSION_SCALE,
    }
