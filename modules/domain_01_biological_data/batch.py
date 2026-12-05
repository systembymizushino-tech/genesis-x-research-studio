"""Batch-effect diagnostics: how much of the expression structure follows donor, age, sex and depth, and
whether those can be told apart at all.

Three views, all on the log-normalised PCA used by the audit:

* **Variance explained.** For each covariate, the R-squared of each principal component on it (one-way
  ANOVA for categories, linear regression for depth), weighted by the component's share of variance.
  Computed over all cells and within each major cell type, because cell identity dominates the first.
* **Neighbourhood mixing.** Within a cell type, the share of each cell's nearest neighbours that come
  from the same donor (or stage, or sex), divided by that level's share of the cell type. 1 means
  well mixed; larger means cells cluster by that covariate.
* **Confounding.** Whether covariates are nested or associated at the donor level (Cramer's V). When
  every donor has one age, a donor batch effect and an age effect cannot be separated with these data,
  and correcting for donor would remove the age signal; the report says so instead of correcting.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def r2_categorical(y: np.ndarray, groups: np.ndarray) -> float:
    total = float(((y - y.mean()) ** 2).sum())
    if total == 0:
        return 0.0
    between = 0.0
    for g in np.unique(groups):
        part = y[groups == g]
        between += len(part) * float((part.mean() - y.mean()) ** 2)
    return between / total


def r2_continuous(y: np.ndarray, x: np.ndarray) -> float:
    if np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1] ** 2)


def variance_explained(scores: np.ndarray, evr: np.ndarray, covariates: dict[str, np.ndarray]) -> dict[str, Any]:
    """Share of the PCA's variance that each covariate accounts for (weighted over components)."""
    weights = np.asarray(evr, dtype=float)
    out = {}
    for name, values in covariates.items():
        values = np.asarray(values)
        numeric = values.dtype.kind in "fiu"
        per_pc = [r2_continuous(scores[:, j], values.astype(float)) if numeric else r2_categorical(scores[:, j], values.astype(str)) for j in range(scores.shape[1])]
        out[name] = {"weighted_r2": float(np.dot(per_pc, weights) / weights.sum()) if weights.sum() else 0.0, "share_of_total": float(np.dot(per_pc, weights)),
                     "per_pc": [round(float(v), 4) for v in per_pc[:10]], "levels": int(len(np.unique(values))) if not numeric else None}
    return out


def mixing(scores: np.ndarray, labels: np.ndarray, *, k: int = 30) -> dict[str, Any]:
    """Observed over expected share of same-level neighbours (1 = mixed, larger = clustered by that level)."""
    from sklearn.neighbors import NearestNeighbors

    labels = np.asarray(labels).astype(str)
    n = len(labels)
    levels, counts = np.unique(labels, return_counts=True)
    if len(levels) < 2 or n <= k:
        return {"ratio": None, "per_level": [], "k": k, "reason": "one level only" if len(levels) < 2 else f"{n} cells, need more than {k}"}
    _, idx = NearestNeighbors(n_neighbors=k + 1).fit(scores).kneighbors(scores)
    same = (labels[idx[:, 1:]] == labels[:, None]).mean(axis=1)
    share = dict(zip(levels, (counts - 1) / (n - 1), strict=True))
    expected = np.asarray([share[x] for x in labels])
    per_level = [{"level": lv, "n_cells": int(c), "observed_same": float(same[labels == lv].mean()), "expected_same": float(share[lv]),
                  "ratio": float(same[labels == lv].mean() / share[lv]) if share[lv] > 0 else None} for lv, c in zip(levels, counts, strict=True)]
    return {"ratio": float(same.mean() / expected.mean()), "observed_same": float(same.mean()), "expected_same": float(expected.mean()), "per_level": per_level, "k": k}


def cramers_v(a: Sequence[str], b: Sequence[str]) -> float | None:
    a, b = np.asarray(a).astype(str), np.asarray(b).astype(str)
    ra, rb = np.unique(a), np.unique(b)
    if len(ra) < 2 or len(rb) < 2:
        return None
    table = np.zeros((len(ra), len(rb)))
    for i, x in enumerate(ra):
        for j, y in enumerate(rb):
            table[i, j] = np.sum((a == x) & (b == y))
    n = table.sum()
    expected = table.sum(1, keepdims=True) @ table.sum(0, keepdims=True) / n
    chi2 = float(((table - expected) ** 2 / np.where(expected > 0, expected, 1)).sum())
    return float(np.sqrt(chi2 / n / (min(table.shape) - 1)))


def confounding(donors: np.ndarray, covariates: dict[str, np.ndarray]) -> dict[str, Any]:
    """Which covariates are fixed within each donor, and Cramer's V between those donor-level covariates."""
    nested = {k: all(len(set(v[donors == d])) == 1 for d in set(donors)) for k, v in covariates.items()}
    keys = [k for k, ok in nested.items() if ok]
    table = []
    for d in sorted(set(donors)):
        first = np.flatnonzero(donors == d)[0]
        table.append({"donor_id": d} | {k: str(covariates[k][first]) for k in keys})
    pairs = [{"a": a, "b": b, "v": cramers_v([r[a] for r in table], [r[b] for r in table])} for i, a in enumerate(keys) for b in keys[i + 1:]]
    return {"n_donors": len(table), "nested_in_donor": nested, "cramers_v": pairs, "donor_table": table}


def diagnose(scores: np.ndarray, evr: np.ndarray, *, donors: Sequence[str], covariates: dict[str, Sequence[Any]], cell_types: Sequence[str] | None,
             depth: np.ndarray, min_cells: int = 100, k: int = 30, max_cell_types: int = 6) -> dict[str, Any]:
    donors_arr = np.asarray([str(d) for d in donors])
    covariates = {k_: vals for k_, vals in covariates.items() if len(set(str(v) for v in vals)) > 1}  # a constant column explains nothing
    cov = {"donor": donors_arr} | {k_: np.asarray([str(v) for v in vals]) for k_, vals in covariates.items()}
    if cell_types is not None:
        cov["cell_type"] = np.asarray([str(c) for c in cell_types])
    cov["log_depth"] = np.log10(np.maximum(np.asarray(depth, dtype=float), 1))
    overall = variance_explained(scores, evr, cov)
    within = []
    if cell_types is not None:
        ct = cov["cell_type"]
        big = [t for t in sorted(set(ct), key=lambda t: -int((ct == t).sum())) if (ct == t).sum() >= min_cells][:max_cell_types]
        for t in big:
            idx = ct == t
            sub = {k_: v[idx] for k_, v in cov.items() if k_ != "cell_type"}
            pcs = scores[idx] - scores[idx].mean(axis=0)
            within.append({"cell_type": t, "n_cells": int(idx.sum()), "n_donors": int(len(set(donors_arr[idx]))),
                           "variance_explained": variance_explained(pcs, evr, sub),
                           "mixing": {k_: mixing(pcs, v, k=k) for k_, v in sub.items() if k_ != "log_depth"}})
    conf = confounding(donors_arr, {k_: cov[k_] for k_ in covariates})
    table = conf.pop("donor_table")
    return {"overall": overall, "within_cell_type": within, "confounding": conf, "donor_table": table, "k": k, "min_cells": min_cells}


def conclusions(report: dict[str, Any], label_key: str) -> list[str]:
    out = []
    conf = report["confounding"]
    if conf["nested_in_donor"].get(label_key):
        out.append(f"Each donor has a single {label_key.replace('_', ' ')}, so a donor batch effect and an effect of {label_key.replace('_', ' ')} cannot be separated in these data. "
                   "Correcting for donor would remove the signal being studied; analyses must treat the donor as the unit instead.")
    for row in conf["cramers_v"]:
        if row["v"] is not None and row["v"] >= 0.5 and label_key in (row["a"], row["b"]):
            other = row["b"] if row["a"] == label_key else row["a"]
            out.append(f"At the donor level, {other} is strongly associated with {label_key.replace('_', ' ')} (Cramer's V = {row['v']:.2f}); its effects can masquerade as ageing.")
    for w in report["within_cell_type"]:
        ve = w["variance_explained"]
        donor, label = ve.get("donor", {}).get("weighted_r2", 0), ve.get(label_key, {}).get("weighted_r2", 0)
        ratio = w["mixing"].get("donor", {}).get("ratio")
        mix = f"; cells sit {ratio:.1f} times as often next to cells of their own donor as random mixing would give" if ratio else ""
        out.append(f"{w['cell_type']}: donor accounts for {donor:.0%} of the PCA variance and {label_key.replace('_', ' ')} for {label:.0%} ({w['n_donors']} donors){mix}.")
    return out
