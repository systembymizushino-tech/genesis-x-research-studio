"""Data-quality and feature-score checks shared by all modules."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def _values(matrix: Any) -> np.ndarray:
    if hasattr(matrix, "tocsr"):
        return np.asarray(matrix.tocsr().data)
    return np.asarray(matrix)


def check_expression_matrix(matrix: Any, *, expect_counts: bool = True) -> dict[str, Any]:
    """Non-finite values, negatives, zero-library rows and integer-likeness."""
    values = _values(matrix)
    issues: list[str] = []
    warnings: list[str] = []
    n_nonfinite = int((~np.isfinite(values)).sum()) if values.size else 0
    n_negative = int((values < 0).sum()) if values.size else 0
    if n_nonfinite:
        issues.append(f"{n_nonfinite} non-finite values")
    if n_negative:
        issues.append(f"{n_negative} negative values")
    row_sums = np.asarray(matrix.sum(axis=1)).ravel() if matrix.shape[0] else np.array([])
    zero_rows = int((row_sums <= 0).sum())
    if zero_rows:
        issues.append(f"{zero_rows} samples with zero total expression")
    integer_like = None
    if values.size and expect_counts:
        sample = values[: min(values.size, 200_000)]
        integer_like = bool(np.allclose(sample, np.round(sample)))
        if not integer_like:
            warnings.append("values are not integer-like; count-based normalization may be inappropriate")
    return {
        "shape": [int(matrix.shape[0]), int(matrix.shape[1])],
        "n_nonfinite": n_nonfinite,
        "n_negative": n_negative,
        "n_zero_library_samples": zero_rows,
        "integer_like": integer_like,
        "issues": issues,
        "warnings": warnings,
    }


def check_identifiers(names: Sequence[object]) -> dict[str, Any]:
    clean = [str(x).strip() for x in names]
    missing = sum(1 for x in clean if not x or x.lower() in {"nan", "none"})
    duplicates = len(clean) - len(set(clean))
    return {"n": len(clean), "n_missing": missing, "n_duplicates": duplicates, "ok": missing == 0 and duplicates == 0}


def check_metadata_columns(columns: Sequence[str], required: Sequence[str]) -> dict[str, Any]:
    missing = [c for c in required if c not in set(columns)]
    return {"required": list(required), "missing": missing, "ok": not missing}


def audit_feature_scores(scores: np.ndarray) -> dict[str, Any]:
    """Count undefined/infinite scores (e.g. F-tests with zero within-class variance).

    Documented procedure: undefined (NaN) scores rank below every finite score;
    +inf scores (perfect separation in training) are kept but reported, because
    with few groups they usually reflect sampling noise rather than biology.
    """
    s = np.asarray(scores, dtype=float)
    return {
        "n_scores": int(s.size),
        "n_nan": int(np.isnan(s).sum()),
        "n_posinf": int(np.isposinf(s).sum()),
        "n_neginf": int(np.isneginf(s).sum()),
        "procedure": "NaN ranked last; +inf retained and reported; selection frequency is not biological importance",
    }


def rank_scores(scores: np.ndarray) -> np.ndarray:
    """Descending order with NaN last (the documented procedure above)."""
    s = np.nan_to_num(np.asarray(scores, dtype=float), nan=-np.inf, posinf=np.finfo(float).max)
    return np.argsort(-s, kind="stable")
