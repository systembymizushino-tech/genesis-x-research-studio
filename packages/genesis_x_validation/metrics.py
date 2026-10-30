"""Classification metrics with group-level aggregation and honest fold summaries."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def accuracy(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    t, p = np.asarray(y_true, dtype=object), np.asarray(y_pred, dtype=object)
    if len(t) == 0:
        raise ValueError("No samples to score.")
    return float(np.mean(t == p))


def balanced_accuracy(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    """Mean per-class recall over the classes present in ``y_true``."""
    t, p = np.asarray(y_true, dtype=object), np.asarray(y_pred, dtype=object)
    recalls = [float(np.mean(p[t == c] == c)) for c in sorted(set(t))]
    return float(np.mean(recalls))


def per_class_recall(y_true: Sequence[str], y_pred: Sequence[str]) -> dict[str, float]:
    t, p = np.asarray(y_true, dtype=object), np.asarray(y_pred, dtype=object)
    return {str(c): float(np.mean(p[t == c] == c)) for c in sorted(set(t))}


def classification_summary(y_true: Sequence[str], y_pred: Sequence[str], *, unit: str) -> dict[str, Any]:
    return {
        "unit": unit,
        "n": int(len(y_true)),
        "accuracy": accuracy(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy(y_true, y_pred),
        "per_class_recall": per_class_recall(y_true, y_pred),
    }


def majority_class_baseline(y_train: Sequence[str], y_test: Sequence[str]) -> dict[str, Any]:
    """The simplest baseline every classifier must be compared against."""
    values, counts = np.unique(np.asarray(y_train, dtype=object), return_counts=True)
    majority = str(values[int(np.argmax(counts))])
    pred = [majority] * len(y_test)
    return {"name": "majority_class", "predicted_label": majority, **classification_summary(y_test, pred, unit="as_test_set")}


def aggregate_group_predictions(
    probabilities: np.ndarray, groups: Sequence[str], labels: Sequence[str], classes: Sequence[str]
) -> list[dict[str, Any]]:
    """One prediction per group from the mean of its units' class probabilities."""
    g = np.asarray([str(x) for x in groups])
    y = np.asarray([str(x) for x in labels])
    rows = []
    for group in sorted(set(g)):
        mask = g == group
        observed = sorted(set(y[mask]))
        mean_p = probabilities[mask].mean(axis=0)
        rows.append(
            {
                "group_id": group,
                "n_units": int(mask.sum()),
                "observed_label": observed[0] if len(observed) == 1 else "|".join(observed),
                "predicted_label": str(classes[int(np.argmax(mean_p))]) if len(observed) == 1 else None,
                "mean_probabilities": {str(c): float(mean_p[i]) for i, c in enumerate(classes)},
            }
        )
    return rows


def summarize_folds(values: Sequence[float | None], *, overlapping: bool) -> dict[str, Any]:
    vals = [float(v) for v in values if v is not None and np.isfinite(v)]
    summary: dict[str, Any] = {"n_folds": len(vals), "mean": None, "std": None, "min": None, "max": None}
    if vals:
        summary.update(
            mean=float(np.mean(vals)),
            std=float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0,
            min=float(np.min(vals)),
            max=float(np.max(vals)),
        )
    if overlapping:
        summary["note"] = "Folds share training groups; they are not independent experiments and the spread understates uncertainty."
    return summary
