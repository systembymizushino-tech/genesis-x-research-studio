"""AGE-X evaluation protocols on the shared validation services.

* all one-donor-per-class held-out splits (overlapping folds),
* hepatocyte (or any cell type) pseudobulk with leave-one-donor-out,
* feature-selection stability audit across leave-one-donor-out folds.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_data.harmonization import normalize_gene_names
from genesis_x_validation.metrics import aggregate_group_predictions, classification_summary, summarize_folds
from genesis_x_validation.quality import rank_scores
from genesis_x_validation.splitters import all_one_group_per_class_combinations, group_label_map, leave_one_group_out, validate_labels_and_groups
from modules.domain_02_age_x import STANDARD_LIMITATIONS
from modules.domain_02_age_x.model import fit_pipeline, log1p_cpm, pipeline_transform


def evaluate_all_donor_splits(
    X: Any, labels: Sequence[object], groups: Sequence[object], feature_names: Sequence[object], *, cell_ids: Sequence[str], max_features: int = 500, seed: int = 42
) -> dict[str, Any]:
    names = normalize_gene_names(feature_names)
    y, g = validate_labels_and_groups(labels, groups)
    Xn = log1p_cpm(X)
    fold_rows, cell_rows, donor_rows = [], [], []
    for fold, split in enumerate(all_one_group_per_class_combinations(y, g), start=1):
        pipe = fit_pipeline(Xn[split.train_idx], y[split.train_idx], names, max_features=max_features, seed=seed)
        Xte = pipeline_transform(pipe, Xn[split.test_idx])
        clf = pipe["classifier"]
        classes = [str(c) for c in clf.classes_]
        pred, probs = clf.predict(Xte).astype(str), clf.predict_proba(Xte)
        y_te, g_te = y[split.test_idx], g[split.test_idx]
        cell = classification_summary(y_te, pred, unit="cell")
        fold_rows.append({
            "fold": fold, "heldout_donors": "|".join(split.heldout_groups), "train_donors": "|".join(split.train_groups),
            "n_train_cells": int(len(split.train_idx)), "n_test_cells": int(len(split.test_idx)),
            "n_nonconstant_train_genes": pipe["n_nonconstant"], "n_selected_genes": len(pipe["feature_names"]),
            "cell_accuracy": cell["accuracy"], "cell_balanced_accuracy": cell["balanced_accuracy"],
        })
        for j, idx in enumerate(split.test_idx):
            cell_rows.append({"fold": fold, "sample_id": str(cell_ids[idx]), "donor_id": str(g_te[j]), "observed_label": str(y_te[j]), "predicted_label": str(pred[j]),
                              **{f"probability_{c}": float(probs[j, k]) for k, c in enumerate(classes)}})
        for row in aggregate_group_predictions(probs, g_te, y_te, classes):
            donor_rows.append({"fold": fold, **{k: v for k, v in row.items() if k != "mean_probabilities"},
                               **{f"mean_probability_{c}": p for c, p in row["mean_probabilities"].items()}})
    donor_acc, donor_bal = [], []
    for fold in sorted({r["fold"] for r in donor_rows}):
        rows = [r for r in donor_rows if r["fold"] == fold]
        s = classification_summary([r["observed_label"] for r in rows], [r["predicted_label"] for r in rows], unit="donor")
        donor_acc.append(s["accuracy"])
        donor_bal.append(s["balanced_accuracy"])
    report = {
        "status": "completed_exhaustive_donor_holdout_evaluation",
        "protocol": {"folds": len(fold_rows), "split_strategy": "all combinations of one held-out donor per class; transforms fitted on training donors only", "max_features": max_features, "seed": seed},
        "dataset": {"n_cells": int(len(y)), "n_genes_available": len(names), "n_donors": int(len(set(g))), "donors_by_label": _donors_by_label(y, g)},
        "cell_level_fold_metrics": {"accuracy": summarize_folds([r["cell_accuracy"] for r in fold_rows], overlapping=True), "balanced_accuracy": summarize_folds([r["cell_balanced_accuracy"] for r in fold_rows], overlapping=True)},
        "donor_level_fold_metrics": {"accuracy": summarize_folds(donor_acc, overlapping=True), "balanced_accuracy": summarize_folds(donor_bal, overlapping=True)},
        "limitations": [*STANDARD_LIMITATIONS, "Folds overlap in training donors; they are not independent studies.", "A cell appears once per fold in which its donor is held out."],
    }
    return {"report": report, "folds": fold_rows, "cells": cell_rows, "donors": donor_rows}


def _donors_by_label(y: np.ndarray, g: np.ndarray) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for donor, label in group_label_map(y, g).items():
        out.setdefault(label, []).append(donor)
    return {k: sorted(v) for k, v in sorted(out.items())}


def pseudobulk(X: Any, labels: Sequence[object], groups: Sequence[object], cell_types: Sequence[object], *, cell_type: str) -> dict[str, Any]:
    """Sum raw counts of one cell type per donor."""
    ct = np.asarray([str(c).strip().lower() for c in cell_types])
    mask = ct == cell_type.strip().lower()
    if not mask.any():
        raise ReadinessError(f"No cells annotated as '{cell_type}'.")
    idx = np.flatnonzero(mask)
    y, g = validate_labels_and_groups(np.asarray(labels, dtype=object)[idx], np.asarray(groups, dtype=object)[idx])
    mapping = group_label_map(y, g)
    donors = sorted(mapping)
    profiles, table = [], []
    for donor in donors:
        rows = idx[g == donor]
        summed = np.asarray(X[rows, :].sum(axis=0)).ravel().astype(np.float64)
        profiles.append(summed)
        table.append({"donor_id": donor, "label": mapping[donor], "n_cells": int(len(rows)), "total_counts": float(summed.sum())})
    return {"profiles": np.vstack(profiles), "donors": donors, "labels": [mapping[d] for d in donors], "table": table, "n_cells": int(mask.sum())}


def pseudobulk_leave_one_donor_out(profiles: np.ndarray, labels: Sequence[str], donors: Sequence[str], feature_names: Sequence[object], *, max_features: int = 500, seed: int = 42) -> dict[str, Any]:
    names = normalize_gene_names(feature_names)
    Xn = log1p_cpm(profiles)
    y = np.asarray(labels, dtype=object)
    predictions = []
    for fold, split in enumerate(leave_one_group_out(y, donors), start=1):
        pipe = fit_pipeline(Xn[split.train_idx], y[split.train_idx], names, max_features=max_features, seed=seed, center=True)
        predicted = str(pipe["classifier"].predict(pipeline_transform(pipe, Xn[split.test_idx]))[0])
        observed = str(y[split.test_idx][0])
        predictions.append({"fold": fold, "donor_id": split.heldout_groups[0], "observed_label": observed, "predicted_label": predicted, "correct": predicted == observed,
                            "runtime_warnings": pipe["score_audit"]["runtime_warnings"]})
    summary = classification_summary([p["observed_label"] for p in predictions], [p["predicted_label"] for p in predictions], unit="donor")
    return {"predictions": predictions, "metrics": summary}


def gene_stability_audit(profiles: np.ndarray, labels: Sequence[str], donors: Sequence[str], feature_names: Sequence[object], *, top_k: int = 500) -> dict[str, Any]:
    """How often each gene is selected across leave-one-donor-out folds.

    Selection frequency is not biological importance or causality.
    """
    from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
    import warnings

    names = np.asarray(normalize_gene_names(feature_names))
    Xn = log1p_cpm(profiles)
    y = np.asarray(labels, dtype=object)
    folds, selections = [], []
    for fold, split in enumerate(leave_one_group_out(y, donors), start=1):
        vf = VarianceThreshold()
        Xv = vf.fit_transform(Xn[split.train_idx])
        variable = np.flatnonzero(vf.get_support())
        selector = SelectKBest(score_func=f_classif, k=min(top_k, Xv.shape[1]))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", RuntimeWarning)
            selector.fit(Xv, y[split.train_idx])
        local = np.flatnonzero(selector.get_support())
        scores = selector.scores_[local]
        for rank, j in enumerate(rank_scores(scores), start=1):
            selections.append({"fold": fold, "heldout_donor": split.heldout_groups[0], "gene": str(names[variable[local[j]]]), "selection_rank": rank, "f_score": float(scores[j])})
        folds.append({"fold": fold, "heldout_donor": split.heldout_groups[0], "n_train_donors": len(split.train_groups), "n_nonconstant_genes": int(len(variable)),
                      "n_selected_genes": int(len(local)), "n_undefined_scores": int(np.isnan(scores).sum()), "runtime_warning_count": len(caught)})
    n_folds = len(folds)
    per_gene: dict[str, dict[str, Any]] = {}
    for row in selections:
        entry = per_gene.setdefault(row["gene"], {"gene": row["gene"], "folds": set(), "ranks": [], "scores": []})
        entry["folds"].add(row["fold"])
        entry["ranks"].append(row["selection_rank"])
        entry["scores"].append(row["f_score"])
    frequency = sorted(
        ({"gene": e["gene"], "selected_folds": len(e["folds"]), "selection_frequency": len(e["folds"]) / n_folds, "mean_selection_rank": float(np.mean(e["ranks"])),
          "median_selection_rank": float(np.median(e["ranks"])), "mean_f_score": float(np.nanmean(e["scores"])) if np.isfinite(e["scores"]).any() else None} for e in per_gene.values()),
        key=lambda r: (-r["selected_folds"], r["mean_selection_rank"]),
    )
    summary = {
        "n_folds": n_folds, "features_selected_per_fold": top_k, "unique_genes_selected": len(frequency),
        "genes_selected_in_every_fold": sum(1 for r in frequency if r["selected_folds"] == n_folds),
        "genes_selected_in_at_least_75_percent_of_folds": sum(1 for r in frequency if r["selection_frequency"] >= 0.75),
        "limitations": ["Selection frequency is not proof of causality or biological importance.", "Overlapping folds are not independent replications.",
                        "F scores are unstable with few donors and zero within-class variance (counted as undefined scores per fold)."],
    }
    return {"summary": summary, "folds": folds, "selections": selections, "frequency": frequency}
