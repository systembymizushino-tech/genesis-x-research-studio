"""Probability calibration diagnostics."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def reliability_table(probabilities: np.ndarray, y_true: Sequence[str], classes: Sequence[str], n_bins: int = 10) -> list[dict[str, Any]]:
    """Confidence vs. accuracy per bin of top-class probability."""
    probs = np.asarray(probabilities, dtype=float)
    cls = np.asarray([str(c) for c in classes])
    confidence = probs.max(axis=1)
    predicted = cls[probs.argmax(axis=1)]
    correct = predicted == np.asarray([str(v) for v in y_true])
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        mask = (confidence > lo) & (confidence <= hi) if lo > 0 else (confidence >= lo) & (confidence <= hi)
        if mask.any():
            rows.append(
                {
                    "bin_low": float(lo),
                    "bin_high": float(hi),
                    "n": int(mask.sum()),
                    "mean_confidence": float(confidence[mask].mean()),
                    "accuracy": float(correct[mask].mean()),
                }
            )
    return rows


def expected_calibration_error(probabilities: np.ndarray, y_true: Sequence[str], classes: Sequence[str], n_bins: int = 10) -> float:
    table = reliability_table(probabilities, y_true, classes, n_bins)
    total = sum(r["n"] for r in table)
    if total == 0:
        raise ValueError("No predictions to calibrate.")
    return float(sum(r["n"] / total * abs(r["accuracy"] - r["mean_confidence"]) for r in table))
