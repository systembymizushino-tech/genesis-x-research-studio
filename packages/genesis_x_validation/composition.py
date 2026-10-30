"""Cell-type composition audit.

Differences in composition between classes are flagged as *potential
confounders*. They are never automatically assigned as the cause of
prediction errors.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def composition_audit(
    cell_types: Sequence[object], groups: Sequence[object], labels: Sequence[object], *, threshold: float = 0.15
) -> dict[str, Any]:
    ct = np.asarray([str(x) for x in cell_types])
    g = np.asarray([str(x) for x in groups])
    y = np.asarray([str(x) for x in labels])
    types = sorted(set(ct))
    per_group: dict[str, dict[str, Any]] = {}
    for group in sorted(set(g)):
        mask = g == group
        counts = {t: int((ct[mask] == t).sum()) for t in types}
        total = int(mask.sum())
        per_group[group] = {
            "label": str(y[mask][0]),
            "n_units": total,
            "proportions": {t: counts[t] / total for t in types},
        }
    per_class: dict[str, dict[str, float]] = {}
    for label in sorted(set(y)):
        members = [v["proportions"] for v in per_group.values() if v["label"] == label]
        per_class[label] = {t: float(np.mean([m[t] for m in members])) for t in types}
    flags = []
    labels_sorted = sorted(per_class)
    for t in types:
        values = [per_class[label][t] for label in labels_sorted]
        spread = max(values) - min(values)
        if spread >= threshold:
            flags.append(
                {
                    "cell_type": t,
                    "max_difference_in_mean_proportion": float(spread),
                    "interpretation": "potential confounder; requires stratified or within-cell-type analysis before attributing errors or signal",
                }
            )
    return {"per_group": per_group, "per_class_mean_proportions": per_class, "potential_confounders": flags, "threshold": threshold}
