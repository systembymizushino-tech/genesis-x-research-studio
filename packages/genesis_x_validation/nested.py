"""Group-aware (donor-aware) cross-validation with strict feasibility planning, and nested tuning.

Three entry points share one fold plan:

* ``group_cv_fixed``: leave-one-group-out with one pre-specified setting (no tuning).
* ``group_cv_sweep``: the same loop for every setting of a grid. It is *descriptive only*: it reports
  every setting and never selects one, because choosing the best setting on the folds that measure it
  is optimistically biased.
* ``nested_group_cv``: leave-one-group-out outside, leave-one-group-out inside each outer training set;
  a setting is chosen on inner folds only, then scored once on the untouched outer group.

Before any model is fitted, ``plan_group_cv`` / ``plan_nested_group_cv`` list every fold with its
training and validation groups and the groups per class on each side. A fold is *infeasible* when a
training set lacks a class (the model cannot learn it) or the pooled inner validation groups lack a
class (balanced accuracy for model selection is undefined). Runs refuse an infeasible plan with a
``ReadinessError`` that carries the whole plan; folds are never skipped silently.

For nested leave-one-group-out, every inner training set keeps every class if and only if every class
has at least three groups (one leaves with the outer fold, one with the inner fold).

The engine passes only row slices of ``X`` to ``fit_predict(X_train, y_train, X_eval, params, seed)``,
so every fitted transform (normalisation that learns from data, feature filters, feature selection,
scaling, the model) must live inside that function and can only ever see training rows.
Metrics are computed on rows; for conclusions about groups (donors), pass one row per group.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.metrics import accuracy, balanced_accuracy, classification_summary, per_class_recall
from genesis_x_validation.splitters import assert_no_group_leakage, group_label_map, validate_labels_and_groups

FitPredict = Callable[[Any, np.ndarray, Any, Mapping[str, Any], int], Sequence[object]]

SELECTION_METRICS: dict[str, Callable[[Sequence[str], Sequence[str]], float]] = {"balanced_accuracy": balanced_accuracy, "accuracy": accuracy}
SCHEMES = ("leave_one_group_out",)
NESTED_MINIMUM_GROUPS_PER_CLASS = 3
TIE_TOLERANCE = 1e-12

# Reason codes used in plans.
OUTER_TRAINING_LACKS_CLASS = "outer_training_lacks_class"
INNER_TRAINING_LACKS_CLASS = "inner_training_lacks_class"
INNER_VALIDATION_LACKS_CLASS = "inner_validation_lacks_class"


# ------------------------------------------------------------------ plans

@dataclass(frozen=True)
class InnerFold:
    index: int
    validation_groups: tuple[str, ...]
    train_groups: tuple[str, ...]
    train_groups_per_class: dict[str, int]
    feasible: bool
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class OuterFold:
    index: int
    heldout_groups: tuple[str, ...]
    heldout_classes: tuple[str, ...]
    train_groups: tuple[str, ...]
    train_groups_per_class: dict[str, int]
    train_units_per_class: dict[str, int]
    feasible: bool
    reasons: tuple[str, ...] = ()
    inner: tuple[InnerFold, ...] = ()
    inner_validation_groups_per_class: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class FoldPlan:
    nested: bool
    outer_scheme: str
    inner_scheme: str | None
    classes: tuple[str, ...]
    n_units: int
    n_groups: int
    groups_per_class: dict[str, int]
    units_per_class: dict[str, int]
    group_labels: dict[str, str]
    outer: tuple[OuterFold, ...]
    feasible: bool
    requirement: str

    @property
    def infeasible_outer_folds(self) -> list[int]:
        return [f.index for f in self.outer if not f.feasible]

    def as_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["infeasible_outer_folds"] = self.infeasible_outer_folds
        out["n_outer_folds"] = len(self.outer)
        out["n_inner_folds"] = sum(len(f.inner) for f in self.outer)
        out["n_infeasible_inner_folds"] = sum(1 for f in self.outer for i in f.inner if not i.feasible)
        return out


def _prepare(labels: Sequence[object], groups: Sequence[object]) -> tuple[np.ndarray, np.ndarray, dict[str, str], tuple[str, ...]]:
    y, g = validate_labels_and_groups(labels, groups)
    y, g = y.astype(str), g.astype(str)
    mapping = group_label_map(y, g)
    return y, g, mapping, tuple(sorted({str(v) for v in y}))


def _per_class(groups: Sequence[str], mapping: dict[str, str], classes: Sequence[str]) -> dict[str, int]:
    return {c: sum(1 for x in groups if mapping[x] == c) for c in classes}


def _check_scheme(scheme: str) -> None:
    if scheme not in SCHEMES:
        raise ValueError(f"Unknown fold scheme '{scheme}'; supported: {', '.join(SCHEMES)}.")


def _plan(labels: Sequence[object], groups: Sequence[object], *, nested: bool, outer_scheme: str, inner_scheme: str | None) -> FoldPlan:
    _check_scheme(outer_scheme)
    if nested:
        _check_scheme(inner_scheme or "")
    y, g, mapping, classes = _prepare(labels, groups)
    all_groups = sorted(mapping)
    outer = []
    for oi, held in enumerate(all_groups, start=1):
        train = [x for x in all_groups if x != held]
        train_pc = _per_class(train, mapping, classes)
        units_pc = {c: int(((g != held) & (y == c)).sum()) for c in classes}
        reasons = [f"{OUTER_TRAINING_LACKS_CLASS}:{c}" for c, n in train_pc.items() if n == 0]
        inner: list[InnerFold] = []
        val_pc: dict[str, int] = {}
        if nested:
            for ii, val in enumerate(train, start=1):
                itrain = [x for x in train if x != val]
                assert_no_group_leakage(itrain, [val])
                ipc = _per_class(itrain, mapping, classes)
                ireasons = tuple(f"{INNER_TRAINING_LACKS_CLASS}:{c}" for c, n in ipc.items() if n == 0)
                inner.append(InnerFold(ii, (val,), tuple(itrain), ipc, not ireasons, ireasons))
            val_pc = _per_class(train, mapping, classes)  # every outer training group validates once
            reasons += sorted({r for i in inner for r in i.reasons})
            reasons += [f"{INNER_VALIDATION_LACKS_CLASS}:{c}" for c, n in val_pc.items() if n == 0 and f"{OUTER_TRAINING_LACKS_CLASS}:{c}" not in reasons]
        assert_no_group_leakage(train, [held])
        outer.append(OuterFold(oi, (held,), (mapping[held],), tuple(train), train_pc, units_pc, not reasons, tuple(reasons), tuple(inner), val_pc))
    requirement = (f"Nested leave-one-group-out keeps every class in every inner training set only if every class has at least "
                   f"{NESTED_MINIMUM_GROUPS_PER_CLASS} groups." if nested else
                   "Leave-one-group-out keeps every class in every training set only if every class has at least 2 groups.")
    return FoldPlan(nested, outer_scheme, inner_scheme if nested else None, classes, int(len(y)), len(all_groups), _per_class(all_groups, mapping, classes),
                    {c: int((y == c).sum()) for c in classes}, dict(sorted(mapping.items())), tuple(outer), all(f.feasible for f in outer), requirement)


def plan_group_cv(labels: Sequence[object], groups: Sequence[object], *, scheme: str = "leave_one_group_out") -> FoldPlan:
    """Fold plan for single-level leave-one-group-out (fixed setting or descriptive sweep)."""
    return _plan(labels, groups, nested=False, outer_scheme=scheme, inner_scheme=None)


def plan_nested_group_cv(labels: Sequence[object], groups: Sequence[object], *, outer_scheme: str = "leave_one_group_out",
                         inner_scheme: str = "leave_one_group_out") -> FoldPlan:
    """Fold plan for nested leave-one-group-out, with every outer and inner fold and its feasibility."""
    return _plan(labels, groups, nested=True, outer_scheme=outer_scheme, inner_scheme=inner_scheme)


def require_feasible(plan: FoldPlan) -> None:
    if not plan.feasible:
        kind = "Nested" if plan.nested else "Grouped"
        raise ReadinessError(
            f"{kind} cross-validation is infeasible for this design: outer fold(s) {plan.infeasible_outer_folds} cannot keep every class "
            f"in training. {plan.requirement} Groups per class: {plan.groups_per_class}. No folds were skipped and nothing was fitted.",
            details={"plan": plan.as_dict()},
        )


# ------------------------------------------------------------------ running

def _check_inputs(X: Any, y: np.ndarray, fit_predict: Any, seed: Any) -> None:
    if X.shape[0] != len(y):
        raise ReadinessError("X must have one row per label.", details={"rows": int(X.shape[0]), "labels": int(len(y))})
    if not callable(fit_predict):
        raise ValueError("fit_predict must be callable.")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)):
        raise ValueError("seed must be an integer.")


def _canonical(params: Mapping[str, Any]) -> str:
    try:
        return json.dumps(dict(params), sort_keys=True)
    except TypeError as exc:
        raise ValueError(f"Grid settings must be JSON-serialisable: {exc}") from exc


def validate_grid(grid: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A non-empty list of settings (dicts) with identical keys and no duplicates; order is the tie-break order."""
    if isinstance(grid, Mapping) or not isinstance(grid, Sequence) or len(grid) == 0:
        raise ValueError("The grid must be a non-empty list of settings.")
    if not all(isinstance(p, Mapping) and p for p in grid):
        raise ValueError("Every grid setting must be a non-empty mapping of parameter names to values.")
    keys = {tuple(sorted(p)) for p in grid}
    if len(keys) != 1:
        raise ValueError(f"Every grid setting must name the same parameters; found {sorted(keys)}.")
    seen: set[str] = set()
    for p in grid:
        c = _canonical(p)
        if c in seen:
            raise ValueError(f"Duplicate grid setting {c}.")
        seen.add(c)
    return [dict(p) for p in grid]


def _metric(name: str) -> Callable[[Sequence[str], Sequence[str]], float]:
    if name not in SELECTION_METRICS:
        raise ValueError(f"Unknown selection metric '{name}'; supported: {', '.join(SELECTION_METRICS)}.")
    return SELECTION_METRICS[name]


def _rows(groups: np.ndarray, members: Sequence[str]) -> np.ndarray:
    return np.flatnonzero(np.isin(groups, list(members)))


def _fit_predict(fit_predict: FitPredict, X: Any, y: np.ndarray, train: np.ndarray, evaluate: np.ndarray, params: Mapping[str, Any], seed: int) -> list[str]:
    pred = fit_predict(X[train], y[train], X[evaluate], dict(params), int(seed))
    pred = [str(p) for p in np.asarray(pred, dtype=object).ravel()]
    if len(pred) != len(evaluate):
        raise ValueError(f"fit_predict returned {len(pred)} predictions for {len(evaluate)} evaluation rows.")
    return pred


def _summary(observed: Sequence[str], predicted: Sequence[str], unit: str) -> dict[str, Any]:
    return classification_summary(list(observed), list(predicted), unit=unit)


def _outer_loop(X: Any, y: np.ndarray, g: np.ndarray, plan: FoldPlan, fit_predict: FitPredict, params_for: Callable[[OuterFold], Mapping[str, Any]], seed: int) -> list[dict[str, Any]]:
    rows = []
    for fold in plan.outer:
        train, test = _rows(g, fold.train_groups), _rows(g, fold.heldout_groups)
        assert_no_group_leakage(np.unique(g[train]), np.unique(g[test]))
        params = params_for(fold)
        pred = _fit_predict(fit_predict, X, y, train, test, params, seed)
        for i, p in zip(test, pred, strict=True):
            rows.append({"fold": fold.index, "group_id": str(g[i]), "observed_label": str(y[i]), "predicted_label": p, "correct": p == str(y[i]), "params": dict(params)})
    return rows


def _majority_baseline(y: np.ndarray, g: np.ndarray, plan: FoldPlan, unit: str) -> dict[str, Any]:
    observed, predicted = [], []
    for fold in plan.outer:
        train, test = _rows(g, fold.train_groups), _rows(g, fold.heldout_groups)
        values, counts = np.unique(y[train], return_counts=True)
        majority = str(values[int(np.argmax(counts))])  # ties: first in sorted class order
        observed += [str(v) for v in y[test]]
        predicted += [majority] * len(test)
    return {"name": "majority_class_of_each_training_set", **_summary(observed, predicted, unit),
            "note": "Under leave-one-group-out, holding a group out lowers its own class's count in training, so this baseline is biased "
                    "downward and can score zero; ties go to the first class in sorted order."}


def group_cv_fixed(X: Any, labels: Sequence[object], groups: Sequence[object], *, fit_predict: FitPredict, params: Mapping[str, Any], seed: int,
                   unit: str = "row") -> dict[str, Any]:
    """Leave-one-group-out with one pre-specified setting. No tuning takes place."""
    plan = plan_group_cv(labels, groups)
    y, g, _, _ = _prepare(labels, groups)
    _check_inputs(X, y, fit_predict, seed)
    params = validate_grid([params])[0]
    require_feasible(plan)
    predictions = _outer_loop(X, y, g, plan, fit_predict, lambda _f: params, seed)
    obs, pred = [p["observed_label"] for p in predictions], [p["predicted_label"] for p in predictions]
    return {"design": "leave_one_group_out_fixed_setting", "params": params, "seed": int(seed), "plan": plan.as_dict(), "predictions": predictions,
            "metrics": _summary(obs, pred, unit), "baseline": _majority_baseline(y, g, plan, unit)}


def group_cv_sweep(X: Any, labels: Sequence[object], groups: Sequence[object], *, fit_predict: FitPredict, grid: Sequence[Mapping[str, Any]], seed: int,
                   unit: str = "row") -> dict[str, Any]:
    """Leave-one-group-out for every grid setting. Descriptive only: no setting is selected or promoted."""
    plan = plan_group_cv(labels, groups)
    y, g, _, _ = _prepare(labels, groups)
    _check_inputs(X, y, fit_predict, seed)
    grid = validate_grid(grid)
    require_feasible(plan)
    settings = []
    for params in grid:
        predictions = _outer_loop(X, y, g, plan, fit_predict, lambda _f, p=params: p, seed)
        obs, pred = [p["observed_label"] for p in predictions], [p["predicted_label"] for p in predictions]
        settings.append({"params": params, "metrics": _summary(obs, pred, unit),
                         "predictions": [{k: v for k, v in p.items() if k != "params"} for p in predictions]})
    return {"design": "leave_one_group_out_grid_sweep", "descriptive_only": True, "selection_permitted": False, "seed": int(seed),
            "note": "Every setting is scored on the same held-out groups. Choosing the best setting from this table would be optimistically biased; "
                    "no setting is selected.",
            "plan": plan.as_dict(), "settings": settings}


def nested_group_cv(X: Any, labels: Sequence[object], groups: Sequence[object], *, fit_predict: FitPredict, grid: Sequence[Mapping[str, Any]], seed: int,
                    selection_metric: str = "balanced_accuracy", unit: str = "row", include_naive: bool = True) -> dict[str, Any]:
    """Nested leave-one-group-out. Each outer fold chooses its setting from pooled inner-validation predictions
    (``selection_metric``, ties broken by grid order) and is then scored once on its held-out group.

    ``include_naive`` adds the best-of-grid score of the single-level sweep on the same outer folds, reported
    as a descriptive optimism gap (it may be negative)."""
    select = _metric(selection_metric)
    plan = plan_nested_group_cv(labels, groups)
    y, g, _, classes = _prepare(labels, groups)
    _check_inputs(X, y, fit_predict, seed)
    grid = validate_grid(grid)
    require_feasible(plan)
    secondary = [m for m in SELECTION_METRICS if m != selection_metric]
    selection: list[dict[str, Any]] = []
    chosen: dict[int, dict[str, Any]] = {}
    for fold in plan.outer:
        scores = []
        for position, params in enumerate(grid):
            obs: list[str] = []
            pred: list[str] = []
            for inner in fold.inner:
                itrain, ival = _rows(g, inner.train_groups), _rows(g, inner.validation_groups)
                assert_no_group_leakage(np.unique(g[itrain]), list(fold.heldout_groups) + list(inner.validation_groups))
                pred += _fit_predict(fit_predict, X, y, itrain, ival, params, seed)
                obs += [str(v) for v in y[ival]]
            row = {"position": position, "params": params, selection_metric: select(obs, pred), **{m: SELECTION_METRICS[m](obs, pred) for m in secondary},
                   "per_class_recall": per_class_recall(obs, pred), "n_validation_units": len(obs), "n_validation_groups": len(fold.inner)}
            scores.append(row)
        best = max(r[selection_metric] for r in scores)
        winner = next(r for r in scores if r[selection_metric] >= best - TIE_TOLERANCE)  # first in grid order among ties
        n_tied = sum(1 for r in scores if r[selection_metric] >= best - TIE_TOLERANCE)
        chosen[fold.index] = winner["params"]
        selection.append({"outer_fold": fold.index, "heldout_groups": list(fold.heldout_groups), "chosen_params": winner["params"], "chosen_position": winner["position"],
                          "n_settings_tied_at_best": n_tied, "inner_scores": scores})
    predictions = _outer_loop(X, y, g, plan, fit_predict, lambda f: chosen[f.index], seed)
    obs, pred = [p["observed_label"] for p in predictions], [p["predicted_label"] for p in predictions]
    counts: dict[str, int] = {}
    for params in chosen.values():
        counts[_canonical(params)] = counts.get(_canonical(params), 0) + 1
    result: dict[str, Any] = {
        "design": "nested_leave_one_group_out", "selection_metric": selection_metric, "secondary_metrics": secondary, "tie_break": "first setting in grid order",
        "grid": grid, "seed": int(seed), "classes": list(classes), "plan": plan.as_dict(), "selection": selection, "predictions": predictions,
        "metrics": _summary(obs, pred, unit), "baseline": _majority_baseline(y, g, plan, unit),
        "choice_stability": {"distinct_settings_chosen": len(counts), "times_chosen": [{"params": json.loads(k), "outer_folds": v} for k, v in counts.items()]},
    }
    if include_naive:
        sweep = group_cv_sweep(X, labels, groups, fit_predict=fit_predict, grid=grid, seed=seed, unit=unit)
        best_naive = max(s["metrics"][selection_metric] for s in sweep["settings"])
        result["naive_comparison"] = {
            "descriptive_only": True,
            "definition": f"best {selection_metric} over the grid, each setting scored on the same single-level folds that pick it",
            "naive_best_of_grid": best_naive,
            "nested": result["metrics"][selection_metric],
            "optimism_gap": best_naive - result["metrics"][selection_metric],
            "note": "The gap is descriptive and can be negative in any single data set.",
        }
    return result
