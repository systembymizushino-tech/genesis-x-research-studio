"""Conformal prediction sets for AGE-X, at the donor level, with the sample-size limit made explicit.

Each donor's hepatocyte pseudobulk profile gets class probabilities from a model trained on the other
donors (leave-one-donor-out, Domain 02's pipeline). Cross-conformal evaluation then gives each donor a
prediction set whose threshold comes from the other donors' scores. With n donors, each set is calibrated
on n - 1 scores, so at alpha = 0.10 a finite threshold needs at least 9 calibration donors (10 in all).
On the TMS liver data (9 donors) every alpha = 0.10 set holds every stage by construction, and the report
says so rather than presenting a misleadingly small set.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from genesis_x_validation.conformal import coverage_interval, cross_conformal_loo, min_calibration_size
from genesis_x_validation.splitters import leave_one_group_out

LIMITATIONS = [
    "Coverage is guaranteed only on average over exchangeable donors, not for any one donor, and only if new donors resemble these.",
    "With 9 donors, each set is calibrated on 8 scores; at alpha = 0.10 a finite threshold needs 9, so every set holds every stage.",
    "Observed coverage over 9 donors is a very uncertain estimate (see its interval).",
    "Probabilities come from the 500-gene pseudobulk classifier, which the falsification battery found no better than shuffled labels for gene stability.",
    "Predicts recorded chronological age-stage labels, not biological age.",
]


def loo_probabilities(profiles: np.ndarray, labels: Sequence[str], donors: Sequence[str], feature_names: Sequence[object], *,
                      max_features: int, seed: int) -> dict[str, Any]:
    """Out-of-fold class probabilities for each donor, from a model trained on the other donors."""
    from genesis_x_data.harmonization import normalize_gene_names
    from modules.domain_02_age_x.model import fit_pipeline, log1p_cpm, pipeline_transform

    names = normalize_gene_names(feature_names)
    y = np.asarray(labels, dtype=object)
    classes = sorted({str(v) for v in y})
    out = []
    for split in leave_one_group_out(y, donors):
        pipe = fit_pipeline(log1p_cpm(profiles[split.train_idx]), y[split.train_idx], names, max_features=max_features, seed=seed, center=True)
        proba = pipe["classifier"].predict_proba(pipeline_transform(pipe, log1p_cpm(profiles[split.test_idx])))[0]
        fitted = [str(c) for c in pipe["classifier"].classes_]
        full = [float(proba[fitted.index(c)]) if c in fitted else 0.0 for c in classes]
        out.append({"donor_id": split.heldout_groups[0], "label": str(y[split.test_idx][0]), "probabilities": full,
                    "predicted": classes[int(np.argmax(full))], "classes_seen_in_training": fitted})
    return {"classes": classes, "donors": out}


def evaluate(loo: dict[str, Any], alphas: Sequence[float], scores: Sequence[str]) -> dict[str, Any]:
    classes = loo["classes"]
    P = np.asarray([d["probabilities"] for d in loo["donors"]])
    labels = [d["label"] for d in loo["donors"]]
    ids = [d["donor_id"] for d in loo["donors"]]
    runs = []
    for kind in scores:
        for alpha in alphas:
            r = cross_conformal_loo(P, labels, classes, alpha=float(alpha), kind=kind, ids=ids)
            lo, hi = coverage_interval(r["covered"], r["n"])
            runs.append({k: v for k, v in r.items()} | {"coverage_interval_95": [lo, hi]})
    n = len(ids)
    feasible = [a for a in alphas if n - 1 >= min_calibration_size(float(a))]
    return {
        "classes": classes, "n_donors": n, "calibration_n_per_donor": n - 1,
        "alphas": list(alphas), "scores": list(scores), "runs": runs,
        "finite_threshold_alphas": feasible,
        "minimum_donors_needed": {str(a): min_calibration_size(float(a)) + 1 for a in alphas},
        "verdict": ("Informative sets are possible only at alpha >= " + str(min(feasible)) if feasible else "No alpha in the grid gives a finite threshold")
                   + f" with {n} donors; at alpha = 0.10 a set needs at least {min_calibration_size(0.10) + 1} donors in all.",
    }
