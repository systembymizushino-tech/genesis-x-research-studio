"""Conformal prediction sets for classifiers, with the finite-sample limits stated rather than hidden.

Split conformal: score each calibration item by how unusual its true label looks to the model, take the
``ceil((n + 1)(1 - alpha))``-th smallest score as the threshold, and give a new item every label whose
score is within it. If calibration and test items are exchangeable, the set contains the true label with
probability at least ``1 - alpha``, marginally over draws.

Two consequences matter for small studies and are reported, never smoothed over:

* With ``n`` calibration items the guarantee needs ``ceil((n + 1)(1 - alpha)) <= n``, i.e.
  ``n >= ceil(1 / alpha) - 1``. Below that the threshold is infinite and every set holds every label.
* Coverage is marginal (on average over items), not per item, and a coverage *estimate* from a few items
  is itself very uncertain.

Scores:

``lac``  1 - p(true label)  (least ambiguous sets)
``aps``  total probability of labels ranked at or above the true label (adaptive prediction sets),
         without randomisation. The same score is used for calibration and prediction, so the guarantee
         holds, but a near-certain prediction can score above the threshold and get an empty set (no
         "include the last label" adjustment is applied).

Sets can be empty (no label is plausible enough at that threshold); an empty set counts as a miss and is
reported separately, never padded with the top label.

``cross_conformal_loo`` evaluates the method when each item's out-of-fold probabilities are available
(leave-one-group-out): each item's set uses the other items' scores as its calibration set.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

SCORES = ("lac", "aps")


def min_calibration_size(alpha: float) -> int:
    """Smallest calibration set for which the split-conformal threshold is finite at level ``alpha``."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1).")
    return max(1, math.ceil(1 / alpha - 1e-12) - 1)


def conformal_quantile(scores: Sequence[float], alpha: float) -> dict[str, Any]:
    """The split-conformal threshold: the ceil((n + 1)(1 - alpha))-th smallest score, or infinity."""
    s = np.sort(np.asarray(scores, dtype=float))
    n = len(s)
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1).")
    k = math.ceil((n + 1) * (1 - alpha) - 1e-12)
    finite = 1 <= k <= n
    return {"n": n, "alpha": alpha, "rank": k, "finite": finite, "threshold": float(s[k - 1]) if finite else math.inf,
            "minimum_n_for_finite_threshold": min_calibration_size(alpha)}


def score(probs: np.ndarray, label_index: int, kind: str = "lac") -> float:
    p = np.asarray(probs, dtype=float)
    if kind == "lac":
        return float(1.0 - p[label_index])
    if kind == "aps":
        order = np.argsort(-p, kind="stable")
        return float(p[order[: int(np.where(order == label_index)[0][0]) + 1]].sum())
    raise ValueError(f"Unknown score '{kind}'; use one of {SCORES}.")


def prediction_set(probs: np.ndarray, classes: Sequence[str], threshold: float, kind: str = "lac") -> list[str]:
    """Every label whose score would be within the threshold."""
    return [str(c) for i, c in enumerate(classes) if score(probs, i, kind) <= threshold + 1e-12]


def split_conformal(cal_probs: np.ndarray, cal_labels: Sequence[str], test_probs: np.ndarray, classes: Sequence[str], *, alpha: float,
                    kind: str = "lac") -> dict[str, Any]:
    classes = [str(c) for c in classes]
    index = {c: i for i, c in enumerate(classes)}
    cal = [score(p, index[str(y)], kind) for p, y in zip(np.asarray(cal_probs), cal_labels, strict=True)]
    q = conformal_quantile(cal, alpha)
    sets = [prediction_set(p, classes, q["threshold"], kind) for p in np.asarray(test_probs)]
    return {"quantile": q, "calibration_scores": cal, "sets": sets, "score": kind}


def cross_conformal_loo(probs: np.ndarray, labels: Sequence[str], classes: Sequence[str], *, alpha: float, kind: str = "lac",
                        ids: Sequence[str] | None = None) -> dict[str, Any]:
    """For each item, a set from its own out-of-fold probabilities with the *other* items' scores as calibration.

    ``probs[i]`` must come from a model that never saw item ``i`` (for example leave-one-group-out).
    """
    classes = [str(c) for c in classes]
    index = {c: i for i, c in enumerate(classes)}
    P = np.asarray(probs, dtype=float)
    y = [str(v) for v in labels]
    names = [str(v) for v in (ids if ids is not None else range(len(y)))]
    scores = [score(P[i], index[y[i]], kind) for i in range(len(y))]
    rows = []
    for i in range(len(y)):
        others = scores[:i] + scores[i + 1:]
        q = conformal_quantile(others, alpha)
        s = prediction_set(P[i], classes, q["threshold"], kind)
        rows.append({"id": names[i], "label": y[i], "score": scores[i], "threshold": q["threshold"] if q["finite"] else None, "finite": q["finite"],
                     "set": s, "covered": y[i] in s, "size": len(s), "probabilities": {c: float(P[i][j]) for j, c in enumerate(classes)}})
    n = len(rows)
    covered = sum(r["covered"] for r in rows)
    informative = sum(1 for r in rows if 0 < r["size"] < len(classes))
    return {"alpha": alpha, "score": kind, "n": n, "calibration_n_per_item": n - 1, "target_coverage": 1 - alpha,
            "empirical_coverage": covered / n if n else None, "covered": covered, "mean_set_size": float(np.mean([r["size"] for r in rows])) if rows else None,
            "informative_sets": informative, "empty_sets": sum(1 for r in rows if r["size"] == 0), "all_thresholds_infinite": all(not r["finite"] for r in rows),
            "minimum_n_for_finite_threshold": min_calibration_size(alpha), "items": rows}


def coverage_interval(covered: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Clopper-Pearson interval for an observed coverage proportion."""
    from scipy.stats import beta

    if n == 0:
        return (0.0, 1.0)
    a = (1 - level) / 2
    lo = 0.0 if covered == 0 else float(beta.ppf(a, covered, n - covered + 1))
    hi = 1.0 if covered == n else float(beta.ppf(1 - a, covered + 1, n - covered))
    return (lo, hi)
