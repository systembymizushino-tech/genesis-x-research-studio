"""Group-aware (donor-aware) splitting and leakage prevention.

Cells, spots or samples from one donor are correlated. Every split here keeps
all units of one group on the same side, and every function returns the held
out *groups* so reports can state the real number of independent units.
"""
from __future__ import annotations

import itertools
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from genesis_x_core.errors import ReadinessError

MISSING_TOKENS = {"", "nan", "none", "unknown", "unassigned", "na", "n/a"}


@dataclass(frozen=True)
class GroupSplit:
    train_idx: np.ndarray
    test_idx: np.ndarray
    heldout_groups: tuple[str, ...]
    train_groups: tuple[str, ...]


def clean_labels(values: Sequence[object], what: str) -> np.ndarray:
    out = np.asarray([str(v).strip() if v is not None else "" for v in values], dtype=object)
    bad = [i for i, v in enumerate(out) if v.lower() in MISSING_TOKENS]
    if bad:
        raise ReadinessError(
            f"{what} contain missing/unknown values at {len(bad)} position(s); resolve them before analysis.",
            details={"field": what, "n_missing": len(bad), "first_positions": bad[:10]},
        )
    return out


def validate_labels_and_groups(labels: Sequence[object], groups: Sequence[object]) -> tuple[np.ndarray, np.ndarray]:
    y = clean_labels(labels, "Target labels")
    g = clean_labels(groups, "Donor/group IDs")
    if len(y) != len(g):
        raise ReadinessError("Label and group arrays must have equal length.")
    if len(set(y)) < 2:
        raise ReadinessError("At least two observed target classes are required.")
    return y, g


def group_label_map(labels: np.ndarray, groups: np.ndarray) -> dict[str, str]:
    """Map each group to its single label; a group with two labels is a data error."""
    mapping: dict[str, str] = {}
    conflicts: dict[str, set[str]] = {}
    for label, group in zip(labels, groups, strict=True):
        previous = mapping.setdefault(str(group), str(label))
        if previous != str(label):
            conflicts.setdefault(str(group), {previous}).add(str(label))
    if conflicts:
        raise ReadinessError(
            "Some donors/groups map to more than one target label; group-level validation is undefined.",
            details={"conflicts": {k: sorted(v) for k, v in conflicts.items()}},
        )
    return mapping


def groups_by_class(labels: np.ndarray, groups: np.ndarray) -> dict[str, list[str]]:
    mapping = group_label_map(labels, groups)
    out: dict[str, list[str]] = {}
    for group, label in mapping.items():
        out.setdefault(label, []).append(group)
    return {k: sorted(v) for k, v in sorted(out.items())}


def assert_no_group_leakage(train_groups: Sequence[str], test_groups: Sequence[str]) -> None:
    overlap = set(map(str, train_groups)) & set(map(str, test_groups))
    if overlap:
        raise ReadinessError("Group leakage: the same donor/group appears in training and test data.", details={"overlap": sorted(overlap)})


def _split(groups: np.ndarray, heldout: set[str]) -> GroupSplit:
    test_mask = np.isin(groups.astype(str), list(heldout))
    te, tr = np.flatnonzero(test_mask), np.flatnonzero(~test_mask)
    split = GroupSplit(tr, te, tuple(sorted(heldout)), tuple(sorted(set(groups[tr].astype(str)))))
    assert_no_group_leakage(split.train_groups, split.heldout_groups)
    return split


def leave_one_group_out(labels: Sequence[object], groups: Sequence[object]) -> Iterator[GroupSplit]:
    y, g = validate_labels_and_groups(labels, groups)
    per_class = groups_by_class(y, g)
    if min(len(v) for v in per_class.values()) < 2:
        raise ReadinessError("Leave-one-group-out needs at least two groups per class.", details={"groups_by_class": per_class})
    for group in sorted(set(g.astype(str))):
        yield _split(g, {group})


def one_group_per_class_holdout(labels: Sequence[object], groups: Sequence[object], seed: int = 42) -> GroupSplit:
    """Hold out exactly one group per class, so every class is in train and test."""
    y, g = validate_labels_and_groups(labels, groups)
    per_class = groups_by_class(y, g)
    too_small = {k: v for k, v in per_class.items() if len(v) < 2}
    if too_small:
        raise ReadinessError("Need at least two independent groups per class for a group-held-out split.", details={"insufficient": too_small})
    rng = np.random.default_rng(seed)
    heldout = {str(rng.choice(per_class[label])) for label in per_class}
    return _split(g, heldout)


def all_one_group_per_class_combinations(labels: Sequence[object], groups: Sequence[object]) -> Iterator[GroupSplit]:
    """Every combination of one held-out group per class (overlapping folds)."""
    y, g = validate_labels_and_groups(labels, groups)
    per_class = groups_by_class(y, g)
    too_small = {k: v for k, v in per_class.items() if len(v) < 2}
    if too_small:
        raise ReadinessError("Need at least two independent groups per class.", details={"insufficient": too_small})
    for combo in itertools.product(*(per_class[c] for c in per_class)):
        yield _split(g, set(combo))


def effective_sample_size(groups: Sequence[object]) -> dict[str, int]:
    """Units vs. independent groups: cell counts are not biological replicates."""
    g = np.asarray([str(x) for x in groups])
    return {"units": int(len(g)), "independent_groups": int(len(set(g)))}
