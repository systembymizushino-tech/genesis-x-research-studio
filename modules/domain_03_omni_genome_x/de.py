"""Donor-aware differential expression on pseudobulk counts, with moderated statistics.

The donor is the unit: cells are first summed per donor (Domain 01's harmonised pseudobulk), so a test
never treats thousands of cells from a few animals as independent replicates. Per gene:

1. counts become log2 counts per million with a prior count of 0.5 (``log2((y + 0.5) / (N + 1) * 1e6)``);
   genes with fewer than ``min_cpm`` CPM in fewer than ``min_samples`` donors are dropped;
2. a linear model (intercept, stage, and sex when it varies and is not collinear) is fitted by least
   squares, giving each coefficient, its unscaled variance and the residual variance with n - p
   degrees of freedom;
3. residual variances are shrunk towards a prior estimated from all genes, whose level follows average
   expression (the empirical Bayes method of Smyth 2004, as in limma-trend, with binned means as the
   smoother): the moderated t uses
   ``(d0 s0^2 + d s^2) / (d0 + d)`` and has ``d + d0`` degrees of freedom;
4. p-values are adjusted by Benjamini-Hochberg across the genes tested.

With few donors per group the moderation matters: it keeps a gene whose few donors happen to agree
closely from looking far more significant than it is.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy import special, stats

from modules.domain_03_omni_genome_x.enrichment import benjamini_hochberg


def log_cpm(counts: np.ndarray, prior: float = 0.5) -> np.ndarray:
    libs = counts.sum(axis=1, keepdims=True)
    return np.log2((counts + prior) / (libs + 1.0) * 1e6)


def trigamma_inverse(x: float) -> float:
    """Solve trigamma(y) = x by Newton's method (limma's trigammaInverse)."""
    if x > 1e7:
        return 1 / np.sqrt(x)
    if x < 1e-6:
        return 1 / x
    y = 0.5 + 1 / x
    for _ in range(50):
        tri = special.polygamma(1, y)
        dif = tri * (1 - tri / x) / special.polygamma(2, y)
        y += dif
        if -dif / y < 1e-8:
            break
    return float(y)


def squeeze_var(s2: np.ndarray, df: float, covariate: np.ndarray | None = None, bins: int = 20) -> tuple[np.ndarray, float, np.ndarray]:
    """Moderated variances: prior degrees of freedom d0 and a prior variance s0^2, which follows average expression
    (``covariate``) through binned means when given (as limma-trend does with a smoother)."""
    s2 = np.maximum(s2, 1e-12)
    e = np.log(s2) - special.digamma(df / 2) + np.log(df / 2)
    if covariate is not None and len(e) >= bins * 5:
        edges = np.quantile(covariate, np.linspace(0, 1, bins + 1))
        which = np.clip(np.searchsorted(edges, covariate, side="right") - 1, 0, bins - 1)
        centres = np.asarray([covariate[which == b].mean() for b in range(bins)])
        means = np.asarray([e[which == b].mean() for b in range(bins)])
        emean = np.interp(covariate, centres, means)
    else:
        emean = np.full_like(e, e.mean())
    evar = float((e - emean).var(ddof=1) - special.polygamma(1, df / 2))
    if evar > 0:
        d0 = 2 * trigamma_inverse(evar)
        s02 = np.exp(emean + special.digamma(d0 / 2) - np.log(d0 / 2))
        post = (d0 * s02 + df * s2) / (d0 + df)
    else:
        d0, s02 = np.inf, np.exp(emean)
        post = s02.copy()
    return post, d0, s02


def design_matrix(stages: Sequence[str], baseline: str, sex: Sequence[str] | None) -> tuple[np.ndarray, list[str]]:
    levels = [baseline] + sorted({s for s in stages if s != baseline})
    cols = [np.ones(len(stages))]
    names = ["intercept"]
    for lv in levels[1:]:
        cols.append(np.asarray([1.0 if s == lv else 0.0 for s in stages]))
        names.append(f"stage[{lv}]")
    if sex is not None and len(set(sex)) > 1:
        ref = sorted(set(sex))[0]
        col = np.asarray([0.0 if x == ref else 1.0 for x in sex])
        X = np.column_stack(cols + [col])
        if np.linalg.matrix_rank(X) == X.shape[1]:
            cols.append(col)
            names.append(f"sex[{sorted(set(sex))[1]}]")
    return np.column_stack(cols), names


def pseudobulk_de(counts: np.ndarray, genes: Sequence[str], stages: Sequence[str], *, baseline: str, contrast: str, sex: Sequence[str] | None = None,
                  min_cpm: float = 1.0, min_samples: int | None = None, trend: bool = True) -> dict[str, Any]:
    """Moderated test of ``contrast`` against ``baseline`` stage; one row per tested gene."""
    counts = np.asarray(counts, dtype=float)
    stages = [str(s) for s in stages]
    n = counts.shape[0]
    if contrast not in stages or baseline not in stages:
        raise ValueError("Both the baseline and the contrast stage need donors.")
    min_samples = min_samples or max(2, min(stages.count(baseline), stages.count(contrast)))
    cpm = counts / np.maximum(counts.sum(axis=1, keepdims=True), 1) * 1e6
    keep = (cpm >= min_cpm).sum(axis=0) >= min_samples
    Y = log_cpm(counts)[:, keep]
    names = np.asarray(genes)[keep]
    X, coef_names = design_matrix(stages, baseline, sex)
    p = X.shape[1]
    df = n - p
    if df < 1:
        raise ValueError(f"{n} donors cannot fit {p} coefficients; no residual degrees of freedom.")
    XtX_inv = np.linalg.inv(X.T @ X)
    B = XtX_inv @ X.T @ Y
    resid = Y - X @ B
    s2 = (resid**2).sum(axis=0) / df
    ave = Y.mean(axis=0)
    post, d0, s02 = squeeze_var(s2, df, covariate=ave if trend else None)
    j = coef_names.index(f"stage[{contrast}]")
    se = np.sqrt(post * XtX_inv[j, j])
    t = B[j] / se
    df_total = df + (d0 if np.isfinite(d0) else 1e6)
    pv = 2 * stats.t.sf(np.abs(t), df_total)
    fdr = np.asarray(benjamini_hochberg(pv.tolist()))
    rows = [{"gene": str(names[i]), "log2fc": float(B[j, i]), "ave_log_cpm": float(ave[i]), "t": float(t[i]), "p": float(pv[i]), "fdr": float(fdr[i])}
            for i in range(len(names))]
    return {"rows": rows, "n_donors": n, "n_tested": int(keep.sum()), "n_filtered": int((~keep).sum()), "design": coef_names, "df_residual": int(df),
            "prior_df": float(d0) if np.isfinite(d0) else None, "prior_var_median": float(np.median(s02)), "trend": trend, "baseline": baseline, "contrast": contrast,
            "donors_per_stage": {s: stages.count(s) for s in sorted(set(stages))}}
