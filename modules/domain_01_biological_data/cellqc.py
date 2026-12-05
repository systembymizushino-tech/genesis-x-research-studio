"""Per-cell quality metrics and outlier flags.

Metrics: total counts, genes detected, and the fraction of counts in mitochondrial (``mt-``/``MT-``),
ribosomal-protein (``Rps``/``Rpl``) and spike-in (``ERCC-``) features. A metric whose features are absent
or carry no counts in the whole dataset is reported as unavailable instead of as a column of zeros.

Outliers are flagged with the median absolute deviation (MAD) rule within each donor, so donor-to-donor
differences in depth are not mistaken for bad cells: low library size and low genes detected on the log
scale, high mitochondrial or spike-in fraction on the linear scale, each beyond ``nmads`` MADs.
Flags are reported; no cell is removed here.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

import numpy as np

from modules.domain_01_biological_data.embedding import as_csr

PATTERNS = {"mito": r"^(mt|MT)-", "ribo": r"^(Rp[sl]\d+[a-zA-Z]?\d*|RP[SL]\d+[A-Z]?\d*)$", "ercc": r"^ERCC-"}


def feature_sets(names: Sequence[str]) -> dict[str, np.ndarray]:
    names = [str(n) for n in names]
    return {k: np.asarray([bool(re.match(p, n)) for n in names]) for k, p in PATTERNS.items()}


def metrics(X: Any, names: Sequence[str]) -> dict[str, Any]:
    M = as_csr(X)
    total = np.asarray(M.sum(axis=1)).ravel().astype(np.float64)
    genes = np.asarray((M > 0).sum(axis=1)).ravel().astype(np.int64)
    out: dict[str, Any] = {"total_counts": total, "n_genes": genes, "available": {"total_counts": True, "n_genes": True}, "features": {}}
    for key, mask in feature_sets(names).items():
        n = int(mask.sum())
        out["features"][key] = n
        if n == 0:
            out[f"pct_{key}"] = None
            out["available"][f"pct_{key}"] = False
            continue
        part = np.asarray(M[:, mask].sum(axis=1)).ravel()
        pct = np.divide(part, total, out=np.zeros_like(total), where=total > 0) * 100
        out[f"pct_{key}"] = pct
        out["available"][f"pct_{key}"] = bool(part.sum() > 0)
    return out


def mad_bounds(values: np.ndarray, nmads: float, *, log: bool) -> tuple[float, float, float, float]:
    v = np.log1p(values) if log else values
    med = float(np.median(v))
    mad = float(np.median(np.abs(v - med))) * 1.4826
    lo, hi = med - nmads * mad, med + nmads * mad
    if log:
        return float(np.expm1(lo)), float(np.expm1(hi)), float(np.expm1(med)), mad
    return lo, hi, med, mad


RULES = (("total_counts", "low", True), ("n_genes", "low", True), ("pct_mito", "high", False), ("pct_ercc", "high", False))


def flag_outliers(m: dict[str, Any], donors: Sequence[str], *, nmads: float = 3.0, min_cells: int = 20) -> dict[str, Any]:
    donors = np.asarray([str(d) for d in donors])
    n = len(donors)
    flags = {rule: np.zeros(n, dtype=bool) for rule, _, _ in RULES}
    bounds: list[dict[str, Any]] = []
    for donor in sorted(set(donors)):
        idx = np.flatnonzero(donors == donor)
        for metric, side, log in RULES:
            values = m.get(metric)
            if values is None or not m["available"].get(metric, False):
                continue
            if len(idx) < min_cells:
                bounds.append({"donor_id": donor, "metric": metric, "skipped": f"{len(idx)} cells, fewer than {min_cells}"})
                continue
            lo, hi, med, mad = mad_bounds(values[idx], nmads, log=log)
            if mad == 0:  # half the cells share one value: no spread to judge against
                bounds.append({"donor_id": donor, "metric": metric, "skipped": "median absolute deviation is zero"})
                continue
            hit = values[idx] < lo if side == "low" else values[idx] > hi
            flags[metric][idx] = hit
            bounds.append({"donor_id": donor, "metric": metric, "side": side, "median": med, "mad": mad, "threshold": lo if side == "low" else hi, "flagged": int(hit.sum())})
    any_flag = np.zeros(n, dtype=bool)
    for f in flags.values():
        any_flag |= f
    return {"flags": flags, "any": any_flag, "bounds": bounds}


def histogram(values: np.ndarray, *, bins: int = 40, log: bool = False) -> dict[str, Any]:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if log:
        v = np.log10(np.maximum(v, 1))
    if not len(v):
        return {"edges": [], "counts": [], "log10": log}
    counts, edges = np.histogram(v, bins=bins)
    return {"edges": [float(e) for e in edges], "counts": [int(c) for c in counts], "log10": log}


def cell_qc(X: Any, names: Sequence[str], donors: Sequence[str], cell_types: Sequence[str] | None = None, *, nmads: float = 3.0, min_cells: int = 20) -> dict[str, Any]:
    m = metrics(X, names)
    out = flag_outliers(m, donors, nmads=nmads, min_cells=min_cells)
    donors_arr = np.asarray([str(d) for d in donors])
    per_donor = []
    for donor in sorted(set(donors_arr)):
        idx = donors_arr == donor
        per_donor.append({"donor_id": donor, "n_cells": int(idx.sum()), "median_total_counts": float(np.median(m["total_counts"][idx])),
                          "median_genes": float(np.median(m["n_genes"][idx])), "flagged": int(out["any"][idx].sum()),
                          **{f"flagged_{k}": int(v[idx].sum()) for k, v in out["flags"].items()}})
    per_type = []
    if cell_types is not None:
        ct = np.asarray([str(c) for c in cell_types])
        for t in sorted(set(ct), key=lambda t: -int((ct == t).sum())):
            idx = ct == t
            per_type.append({"cell_type": t, "n_cells": int(idx.sum()), "flagged": int(out["any"][idx].sum()), "median_genes": float(np.median(m["n_genes"][idx]))})
    unavailable = [k for k, ok in m["available"].items() if not ok]
    notes = []
    for key in unavailable:
        n = m["features"].get(key.replace("pct_", ""), 0)
        notes.append(f"{key}: {'no matching features' if n == 0 else f'{n} matching features carry no counts in this file'}; not used as a QC signal.")
    return {
        "n_cells": int(len(donors_arr)), "nmads": nmads, "min_cells_per_donor": min_cells,
        "available": m["available"], "features": m["features"], "notes": notes,
        "flagged": {k: int(v.sum()) for k, v in out["flags"].items()} | {"any": int(out["any"].sum())},
        "bounds": out["bounds"], "per_donor": per_donor, "per_cell_type": per_type,
        "histograms": {"total_counts": histogram(m["total_counts"], log=True), "n_genes": histogram(m["n_genes"]),
                       **({"pct_ribo": histogram(m["pct_ribo"])} if m["available"].get("pct_ribo") else {}),
                       **({"pct_mito": histogram(m["pct_mito"])} if m["available"].get("pct_mito") else {})},
        "_per_cell": {"total_counts": m["total_counts"], "n_genes": m["n_genes"], "outlier": out["any"]},
    }
