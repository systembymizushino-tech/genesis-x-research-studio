"""An epigenetic age clock: elastic-net regression of chronological age on CpG beta values.

Evaluation is nested so that no held-out sample influences its own prediction:

1. The samples are split into ``outer_folds`` folds, stratified by age decile.
2. Within each training part only: probes missing in more than ``max_probe_missing`` of samples are
   dropped, the remaining missing values are filled with the training median, the ``top_k`` CpGs most
   correlated with age (absolute Pearson r) are kept, and an elastic net (``l1_ratio``) is fitted with
   its penalty chosen by ``inner_folds``-fold cross-validation on that training part.
3. The fold's held-out samples are predicted once.

The out-of-fold predictions give the clock's error (MAE, RMSE, Pearson r, R^2) against a baseline that
predicts the training mean. "Age acceleration" is the out-of-fold residual (predicted minus actual) and,
because elastic nets pull predictions towards the mean, also the residual after regressing predicted
on actual age. A group check trains on one level of ``group_column`` (for example ethnicity) and
predicts the other, which is a within-study transfer test, not independent replication. The final
model is refitted on every sample with the same procedure; its coefficients are what a new sample
would be scored with.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy import stats

LIMITATIONS = [
    "Chronological age is the target; an epigenetic age is an estimate of it, and its residual is called acceleration only by convention.",
    "One cohort of whole blood (Hannum et al. 2013, 656 adults aged 19 to 101); blood cell composition is not adjusted for.",
    "Beta values are used as submitted; no normalisation or annotation-based probe filtering (cross-reactive or SNP probes) is applied.",
    "The ethnicity transfer check uses the same laboratory protocol and array; it is not an independent replication.",
]


def stratified_folds(age: np.ndarray, k: int, seed: int) -> np.ndarray:
    """Fold index per sample, balanced across age deciles."""
    rng = np.random.default_rng(seed)
    fold = np.empty(len(age), dtype=int)
    order = np.argsort(age, kind="stable")
    for start in range(0, len(order), k):
        block = order[start:start + k]
        fold[block] = rng.permutation(k)[: len(block)]
    return fold


def _fill(X: np.ndarray, medians: np.ndarray) -> np.ndarray:
    bad = ~np.isfinite(X)
    if bad.any():
        X = X.copy()
        X[bad] = np.take(medians, np.nonzero(bad)[1])
    return X


def screen(B, rows: np.ndarray, age: np.ndarray, *, top_k: int, max_missing: float, chunk: int = 25_000) -> dict[str, np.ndarray]:
    """On the training samples ``rows`` only: usable probes, their medians and the ``top_k`` by |r| with age.

    ``B`` is probes x samples (a memory map is fine); it is read in probe chunks.
    """
    n_probes = B.shape[0]
    a = age - age.mean()
    a_norm = np.sqrt((a ** 2).sum())
    r = np.zeros(n_probes, dtype=np.float32)
    med = np.zeros(n_probes, dtype=np.float32)
    usable = np.zeros(n_probes, dtype=bool)
    for start in range(0, n_probes, chunk):
        block = np.asarray(B[start:start + chunk][:, rows], dtype=np.float32)
        finite = np.isfinite(block)
        ok = 1 - finite.mean(axis=1) <= max_missing
        m = np.nanmedian(np.where(finite, block, np.nan), axis=1) if not finite.all() else np.median(block, axis=1)
        block = np.where(finite, block, m[:, None])
        c = block - block.mean(axis=1, keepdims=True)
        den = np.sqrt((c ** 2).sum(axis=1)) * a_norm
        rr = np.divide(c @ a, den, out=np.zeros(len(c)), where=den > 0)
        r[start:start + chunk], med[start:start + chunk], usable[start:start + chunk] = rr, m, ok & (den > 0)
    score = np.where(usable, np.abs(r), -1.0)
    top = np.argsort(-score, kind="stable")[: min(top_k, int(usable.sum()))]
    return {"top": np.sort(top), "r": r, "median": med, "usable": usable}


def fit(B, rows: np.ndarray, age: np.ndarray, *, top_k: int, max_missing: float, l1_ratio: float, inner_folds: int, n_alphas: int,
        seed: int) -> dict[str, Any]:
    """Screen and fit on training samples ``rows``; returns the model on the beta scale."""
    from sklearn.linear_model import ElasticNetCV

    sc = screen(B, rows, age, top_k=top_k, max_missing=max_missing)
    idx = sc["top"]
    X = _fill(np.asarray(B[idx][:, rows], dtype=np.float64).T, sc["median"][idx].astype(np.float64))
    mean, sd = X.mean(axis=0), X.std(axis=0)
    sd[sd == 0] = 1.0
    en = ElasticNetCV(l1_ratio=l1_ratio, alphas=n_alphas, cv=inner_folds, max_iter=5000, tol=1e-3, random_state=seed, selection="cyclic")
    en.fit((X - mean) / sd, age)
    coef = en.coef_ / sd
    keep = np.flatnonzero(coef != 0)
    return {"probes": idx[keep], "coef": coef[keep], "intercept": float(en.intercept_ - (en.coef_ / sd * mean).sum()), "alpha": float(en.alpha_),
            "fill": sc["median"][idx[keep]], "n_screened": int(len(idx)), "n_usable": int(sc["usable"].sum()), "screen_r": sc["r"]}


def predict(model: dict[str, Any], B, cols: np.ndarray) -> np.ndarray:
    if not len(model["probes"]):
        return np.full(len(cols), model["intercept"])
    order = np.argsort(model["probes"])
    probes = model["probes"][order]
    X = _fill(np.asarray(B[probes][:, cols], dtype=np.float64).T, np.asarray(model["fill"], dtype=np.float64)[order])
    return X @ np.asarray(model["coef"])[order] + model["intercept"]


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    err = predicted - actual
    ss_res, ss_tot = float((err ** 2).sum()), float(((actual - actual.mean()) ** 2).sum())
    return {"n": int(len(actual)), "mae": float(np.abs(err).mean()), "median_ae": float(np.median(np.abs(err))), "rmse": float(np.sqrt((err ** 2).mean())),
            "pearson_r": float(stats.pearsonr(actual, predicted).statistic) if len(actual) > 2 and np.std(predicted) > 0 else None,
            "r2": 1 - ss_res / ss_tot if ss_tot > 0 else None, "mean_error": float(err.mean())}


def acceleration(actual: np.ndarray, predicted: np.ndarray) -> dict[str, Any]:
    """Raw residual and the residual after regressing predicted on actual age (removes regression to the mean)."""
    fit_ = stats.linregress(actual, predicted)
    adjusted = predicted - (fit_.intercept + fit_.slope * actual)
    return {"raw": predicted - actual, "adjusted": adjusted, "slope": float(fit_.slope), "intercept": float(fit_.intercept)}


def compare_groups(values: np.ndarray, groups: Sequence[str]) -> dict[str, Any]:
    g = np.asarray([str(x) for x in groups])
    levels = sorted(set(g))
    out: dict[str, Any] = {"levels": {lv: {"n": int((g == lv).sum()), "mean": float(values[g == lv].mean()), "sd": float(values[g == lv].std(ddof=1))} for lv in levels}}
    if len(levels) == 2:
        a, b = values[g == levels[0]], values[g == levels[1]]
        t = stats.ttest_ind(a, b, equal_var=False)
        out |= {"difference": float(a.mean() - b.mean()), "welch_t": float(t.statistic), "p": float(t.pvalue), "test": "Welch t-test"}
    elif len(levels) > 2:
        f = stats.f_oneway(*[values[g == lv] for lv in levels])
        out |= {"anova_f": float(f.statistic), "p": float(f.pvalue), "test": "one-way ANOVA"}
    return out


def nested_clock(B, age: np.ndarray, *, outer_folds: int, inner_folds: int, top_k: int, max_missing: float, l1_ratio: float, n_alphas: int,
                 seed: int, log=None, cancelled=None) -> dict[str, Any]:
    folds = stratified_folds(age, outer_folds, seed)
    oof = np.full(len(age), np.nan)
    per_fold, counts = [], {}
    for f in range(outer_folds):
        train, test = np.flatnonzero(folds != f), np.flatnonzero(folds == f)
        model = fit(B, train, age[train], top_k=top_k, max_missing=max_missing, l1_ratio=l1_ratio, inner_folds=inner_folds, n_alphas=n_alphas, seed=seed + f)
        oof[test] = predict(model, B, test)
        for p in model["probes"].tolist():
            counts[p] = counts.get(p, 0) + 1
        per_fold.append({"fold": f, "n_train": int(len(train)), "n_test": int(len(test)), "alpha": model["alpha"], "n_cpgs": int(len(model["probes"])),
                         **{k: v for k, v in metrics(age[test], oof[test]).items() if k in ("mae", "pearson_r")}})
        if log:
            log(f"outer fold {f + 1}/{outer_folds}: {len(model['probes'])} CpGs, MAE {per_fold[-1]['mae']:.2f}")
        if cancelled:
            cancelled()
    return {"folds": folds, "oof": oof, "per_fold": per_fold, "selection_counts": counts}
