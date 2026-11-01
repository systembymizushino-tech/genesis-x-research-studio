"""R-1: nested donor-level cross-validation. Synthetic data only: these test software and statistical behaviour, not biology."""
import json

import numpy as np
import pytest

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.nested import (
    INNER_TRAINING_LACKS_CLASS,
    OUTER_TRAINING_LACKS_CLASS,
    group_cv_fixed,
    group_cv_sweep,
    nested_group_cv,
    plan_group_cv,
    plan_nested_group_cv,
)
from modules.domain_18_model_reliability.nested_cv import age_x_fit_predict, compare_with_recorded, evaluate
from tests.support import auth, register_synthetic, run_workflow, synthetic_counts

AGE_X_LAYOUT = {"3m": 4, "18m": 3, "24m": 2}


def design(per_class, *, rows_per_group=1, n_features=12, signal=0.0, seed=0):
    """Column 0 holds the group's code so a recording model can see which groups it was given; the rest are features."""
    rng = np.random.default_rng(seed)
    labels, groups, rows = [], [], []
    codes = {}
    for k, (cls, n) in enumerate(per_class.items()):
        for j in range(n):
            gid = f"{cls}_{j}"
            codes[gid] = float(len(codes))
            for _ in range(rows_per_group):
                x = rng.normal(size=n_features)
                if signal:
                    x[k % n_features] += signal
                rows.append([codes[gid], *x])
                labels.append(cls)
                groups.append(gid)
    return np.asarray(rows), labels, groups, {v: k for k, v in codes.items()}


def centroid_fit_predict(X_train, y_train, X_eval, params, seed):
    """Top-k features by a one-way F statistic, then nearest class centroid. Column 0 (the group code) is never used."""
    Xt, Xe = X_train[:, 1:], X_eval[:, 1:]
    classes = sorted(set(y_train))
    means = np.vstack([Xt[y_train == c].mean(axis=0) for c in classes])
    grand = Xt.mean(axis=0)
    between = sum((y_train == c).sum() * (means[i] - grand) ** 2 for i, c in enumerate(classes))
    within = sum(((Xt[y_train == c] - means[i]) ** 2).sum(axis=0) for i, c in enumerate(classes)) + 1e-9
    keep = np.argsort(-(between / within), kind="stable")[: int(params["k"])]
    d = ((Xe[:, None, keep] - means[None, :, keep]) ** 2).sum(axis=2)
    return [classes[i] for i in d.argmin(axis=1)]


class Recorder:
    def __init__(self, decode, inner=centroid_fit_predict):
        self.decode, self.inner, self.calls = decode, inner, []

    def __call__(self, X_train, y_train, X_eval, params, seed):
        self.calls.append(({self.decode[c] for c in X_train[:, 0]}, {self.decode[c] for c in X_eval[:, 0]}, len(X_eval)))
        return self.inner(X_train, y_train, X_eval, params, seed)


GRID = [{"k": 1}, {"k": 3}, {"k": 8}]


# ------------------------------------------------------------------ feasibility planning

def test_plan_reports_exactly_the_infeasible_folds_of_the_age_x_layout():
    _, labels, groups, _ = design(AGE_X_LAYOUT)
    plan = plan_nested_group_cv(labels, groups)
    assert not plan.feasible and plan.groups_per_class == {"18m": 3, "24m": 2, "3m": 4}
    assert len(plan.outer) == 9 and sum(len(f.inner) for f in plan.outer) == 72
    bad = [f for f in plan.outer if not f.feasible]
    assert [f.heldout_classes for f in bad] == [("24m",), ("24m",)]
    for f in bad:
        assert f.train_groups_per_class == {"18m": 3, "24m": 1, "3m": 4}
        assert f.reasons == (f"{INNER_TRAINING_LACKS_CLASS}:24m",)
        broken = [i for i in f.inner if not i.feasible]
        assert len(broken) == 1 and broken[0].validation_groups == tuple(g for g in f.train_groups if g.startswith("24m"))
    by_class = {f.heldout_classes[0]: f.train_groups_per_class for f in plan.outer if f.feasible}
    assert by_class == {"3m": {"18m": 3, "24m": 2, "3m": 3}, "18m": {"18m": 2, "24m": 2, "3m": 4}}
    assert plan.as_dict()["n_infeasible_inner_folds"] == 2
    assert plan_group_cv(labels, groups).feasible  # single-level leave-one-donor-out keeps every class


@pytest.mark.parametrize("layout, nested_ok, single_ok", [
    ({"a": 3, "b": 3, "c": 3}, True, True),
    ({"a": 3, "b": 3, "c": 2}, False, True),
    ({"a": 2, "b": 2}, False, True),
    ({"a": 3, "b": 1}, False, False),
])
def test_three_groups_per_class_is_the_nested_boundary(layout, nested_ok, single_ok):
    _, labels, groups, _ = design(layout)
    assert plan_nested_group_cv(labels, groups).feasible is nested_ok
    single = plan_group_cv(labels, groups)
    assert single.feasible is single_ok
    if not single_ok:
        assert any(r.startswith(OUTER_TRAINING_LACKS_CLASS) for f in single.outer for r in f.reasons)


def test_infeasible_designs_are_refused_before_anything_is_fitted():
    X, labels, groups, decode = design(AGE_X_LAYOUT)
    rec = Recorder(decode)
    with pytest.raises(ReadinessError, match="infeasible") as err:
        nested_group_cv(X, labels, groups, fit_predict=rec, grid=GRID, seed=1)
    expected = [f.index for f in plan_nested_group_cv(labels, groups).outer if f.heldout_classes == ("24m",)]
    assert len(expected) == 2 and err.value.details["plan"]["infeasible_outer_folds"] == expected and rec.calls == []
    X1, labels1, groups1, decode1 = design({"a": 3, "b": 1})
    rec1 = Recorder(decode1)
    for run in (lambda: group_cv_fixed(X1, labels1, groups1, fit_predict=rec1, params={"k": 1}, seed=1),
                lambda: group_cv_sweep(X1, labels1, groups1, fit_predict=rec1, grid=GRID, seed=1)):
        with pytest.raises(ReadinessError):
            run()
    assert rec1.calls == []


# ------------------------------------------------------------------ leakage and determinism

def test_no_group_is_ever_on_both_sides_at_any_level():
    X, labels, groups, decode = design({"a": 3, "b": 3, "c": 3}, rows_per_group=3, signal=2.0)
    rec = Recorder(decode)
    nested_group_cv(X, labels, groups, fit_predict=rec, grid=GRID, seed=1)
    everyone = set(groups)
    n_groups, n_grid = 9, len(GRID)
    inner_calls = [c for c in rec.calls if len(c[0] | c[1]) == n_groups - 1]
    outer_calls = [c for c in rec.calls if c[0] | c[1] == everyone]
    assert len(inner_calls) == n_groups * n_grid * (n_groups - 1)  # every inner fold of every setting
    assert len(outer_calls) == n_groups + n_groups * n_grid       # nested outer scoring + the naive sweep
    assert len(inner_calls) + len(outer_calls) == len(rec.calls)
    for train, evaluate_on, n_rows in rec.calls:
        assert not train & evaluate_on and len(evaluate_on) == 1 and n_rows == 3  # whole groups only, never split
    for train, evaluate_on, _ in inner_calls:
        (outer_heldout,) = everyone - train - evaluate_on
        assert outer_heldout not in train | evaluate_on


def test_nested_cv_is_deterministic_and_ties_follow_grid_order():
    X, labels, groups, decode = design({"a": 3, "b": 3, "c": 3}, signal=1.5, seed=4)
    first = nested_group_cv(X, labels, groups, fit_predict=centroid_fit_predict, grid=GRID, seed=7)
    second = nested_group_cv(X, labels, groups, fit_predict=centroid_fit_predict, grid=GRID, seed=7)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)

    def ignores_params(X_train, y_train, X_eval, params, seed):
        return centroid_fit_predict(X_train, y_train, X_eval, {"k": 3}, seed)

    tied = nested_group_cv(X, labels, groups, fit_predict=ignores_params, grid=GRID, seed=7)
    assert all(s["chosen_position"] == 0 and s["n_settings_tied_at_best"] == len(GRID) for s in tied["selection"])


def test_selection_uses_balanced_accuracy_and_reports_accuracy_second():
    X, labels, groups, _ = design({"a": 3, "b": 3, "c": 3}, signal=1.0, seed=2)
    out = nested_group_cv(X, labels, groups, fit_predict=centroid_fit_predict, grid=GRID, seed=1)
    assert out["selection_metric"] == "balanced_accuracy" and out["secondary_metrics"] == ["accuracy"]
    for s in out["selection"]:
        best = max(r["balanced_accuracy"] for r in s["inner_scores"])
        assert s["inner_scores"][s["chosen_position"]]["balanced_accuracy"] == best
        assert all({"accuracy", "per_class_recall", "n_validation_groups"} <= set(r) for r in s["inner_scores"])
    assert {"accuracy", "balanced_accuracy", "per_class_recall"} <= set(out["metrics"]) and out["baseline"]["name"]


# ------------------------------------------------------------------ invalid configurations

def test_invalid_configurations_are_rejected():
    X, labels, groups, _ = design({"a": 3, "b": 3, "c": 3})
    run = lambda **kw: nested_group_cv(**({"X": X, "labels": labels, "groups": groups, "fit_predict": centroid_fit_predict, "grid": GRID, "seed": 1} | kw))  # noqa: E731
    for grid in ([], {"k": 1}, [{"k": 1}, {"k": 1}], [{"k": 1}, {"j": 2}], [{}], ["k"]):
        with pytest.raises(ValueError):
            run(grid=grid)
    with pytest.raises(ValueError, match="selection metric"):
        run(selection_metric="auc")
    with pytest.raises(ValueError, match="seed"):
        run(seed="1")
    with pytest.raises(ValueError, match="predictions"):
        run(fit_predict=lambda Xt, yt, Xe, p, s: [])
    with pytest.raises(ReadinessError, match="one row per label"):
        run(X=X[:-1])
    with pytest.raises(ValueError, match="scheme"):
        plan_nested_group_cv(labels, groups, inner_scheme="kfold")
    with pytest.raises(ReadinessError, match="missing"):
        run(labels=[*labels[:-1], "unknown"])
    with pytest.raises(ReadinessError, match="more than one target label"):
        run(labels=["a", "b", *labels[2:]], groups=["a_0", "a_0", *groups[2:]])
    with pytest.raises(ReadinessError, match="two observed target classes"):
        run(labels=["a"] * len(labels))


# ------------------------------------------------------------------ statistical behaviour on suitable synthetic designs

def test_null_data_is_not_scored_above_chance():
    """Pure noise, 6 donors per class: nested balanced accuracy must not exceed 1/3 by more than 3 standard errors.
    Leave-one-out designs can sit below chance on noise, so the check is one-sided; the naive gap is reported, not asserted."""
    nested, naive = [], []
    for rep in range(60):
        X, labels, groups, _ = design({"a": 6, "b": 6, "c": 6}, n_features=10, seed=1000 + rep)
        out = nested_group_cv(X, labels, groups, fit_predict=centroid_fit_predict, grid=GRID, seed=rep)
        nested.append(out["metrics"]["balanced_accuracy"])
        naive.append(out["naive_comparison"]["naive_best_of_grid"])
    se = np.std(nested, ddof=1) / np.sqrt(len(nested))
    assert np.mean(nested) <= 1 / 3 + 3 * se, (np.mean(nested), se)
    assert all(0.0 <= v <= 1.0 for v in naive)


def test_planted_signal_is_recovered():
    X, labels, groups, _ = design({"a": 6, "b": 6, "c": 6}, n_features=10, signal=3.0, seed=11)
    out = nested_group_cv(X, labels, groups, fit_predict=centroid_fit_predict, grid=GRID, seed=0)
    assert out["metrics"]["balanced_accuracy"] >= 0.8
    assert sum(c["outer_folds"] for c in out["choice_stability"]["times_chosen"]) == 18


# ------------------------------------------------------------------ AGE-X: fixed setting, sweep, report

def _synthetic_bulk(per_class=None, seed=7):
    from modules.domain_02_age_x.evaluation import pseudobulk

    if per_class is None:
        X, labels, donors, cell_types, genes = synthetic_counts(seed=seed)
        return pseudobulk(X, labels, donors, cell_types, cell_type="hepatocyte"), genes
    rng = np.random.default_rng(seed)
    profiles, labels, donors, table = [], [], [], []
    for k, (cls, n) in enumerate(per_class.items()):
        for j in range(n):
            p = rng.poisson(200, 60).astype(float)
            p[2 * k: 2 * k + 2] += 400
            profiles.append(p)
            labels.append(cls)
            donors.append(f"{cls}_{j}")
            table.append({"donor_id": f"{cls}_{j}", "label": cls, "n_cells": 10, "total_counts": float(p.sum())})
    return {"profiles": np.vstack(profiles), "labels": labels, "donors": donors, "table": table, "n_cells": 10 * len(donors)}, [f"Gene{i}" for i in range(60)]


def test_fixed_setting_reproduces_domain_02_prediction_for_prediction():
    from modules.domain_02_age_x.evaluation import pseudobulk_leave_one_donor_out

    bulk, genes = _synthetic_bulk()
    recorded = pseudobulk_leave_one_donor_out(bulk["profiles"], bulk["labels"], bulk["donors"], genes, max_features=10, seed=42)
    rerun = group_cv_fixed(bulk["profiles"], bulk["labels"], bulk["donors"], fit_predict=age_x_fit_predict(genes), params={"max_features": 10}, seed=42, unit="donor")
    same = compare_with_recorded(rerun, recorded)
    assert same["predictions_identical"] and same["metrics_identical"], same
    tampered = json.loads(json.dumps(recorded))
    tampered["predictions"][0]["predicted_label"] = "not a stage"
    tampered["metrics"]["accuracy"] = 0.0
    diff = compare_with_recorded(rerun, tampered)
    assert not diff["predictions_identical"] and diff["prediction_differences"][0]["donor_id"] == recorded["predictions"][0]["donor_id"]
    assert not diff["metrics_identical"]


def test_report_on_a_feasible_design_runs_nested_and_never_promotes_a_sweep_winner():
    bulk, genes = _synthetic_bulk({"a": 3, "b": 3, "c": 3})
    out = evaluate(bulk, genes, fixed_max_features=10, sweep_max_features=[2, 10, 30], seed=1, selection_metric="balanced_accuracy", references=[])
    assert out["status"] == "completed_nested_evaluation" and out["nested"]["metrics"]["balanced_accuracy"] >= 0.8
    assert out["fixed_configuration_check"]["status"] == "no_recorded_reference"
    sweep = out["descriptive_sweep"]
    assert sweep["descriptive_only"] is True and sweep["selection_permitted"] is False
    assert not {"best", "winner", "selected"} & set(sweep) and len(sweep["settings"]) == 3
    with pytest.raises(ValueError):
        evaluate(bulk, genes, fixed_max_features=10, sweep_max_features="10", seed=1, selection_metric="balanced_accuracy", references=[])


def test_workflow_reports_infeasibility_and_rechecks_the_recorded_run(client, h5ad_path):
    from genesis_x_provenance import resolve_uri, sha256_file

    assert client.get("/api/v1/benchmarks/nested-cv", headers=auth("alice")).json()["available"] is False
    version = register_synthetic(client, h5ad_path)
    params = {"max_features": 10}
    recorded = run_workflow(client, "aging.pseudobulk_evaluation", {"dataset_version_id": version}, params)
    rec_report = next(r for r in client.get(f"/api/v1/reports/runs/{recorded['id']}", headers=auth("alice")).json()["results"]
                      if r["result_type"] == "age_x_pseudobulk_evaluation")
    before = sha256_file(resolve_uri(rec_report["payload_uri"]))

    run = run_workflow(client, "reliability.nested_cv", {"dataset_version_id": version}, {"fixed_max_features": 10, "sweep_max_features": [5, 10, 20]})
    result = next(r for r in client.get(f"/api/v1/reports/runs/{run['id']}", headers=auth("alice")).json()["results"]
                  if r["result_type"] == "reliability_nested_cv_report")
    report = json.loads(resolve_uri(result["payload_uri"]).read_text(encoding="utf-8"))
    assert report["status"] == "nested_tuning_infeasible" and report["nested"] is None
    assert [f["heldout_classes"] for f in report["feasibility"]["infeasible_outer_folds"]] == [["24 month-old stage"], ["24 month-old stage"]]
    assert report["effective_sample_size"]["donors_per_class"] == {"18 month-old stage": 3, "24 month-old stage": 2, "3 month-old stage": 4}
    fixed = report["fixed_configuration_check"]
    assert fixed["status"] == "matches_all_recorded_runs" and fixed["n_recorded_runs_compared"] == 1
    assert fixed["comparisons"][0]["reference_run_id"] == recorded["id"] and fixed["comparisons"][0]["payload_sha256_verified"]
    assert "not an independent scientific replication" in fixed["description"]
    assert report["descriptive_sweep"]["selection_permitted"] is False and len(report["descriptive_sweep"]["settings"]) == 3
    assert sha256_file(resolve_uri(rec_report["payload_uri"])) == before  # the recorded result is read, never rewritten

    served = client.get("/api/v1/benchmarks/nested-cv", headers=auth("alice")).json()  # what the /models page reads
    assert served["available"] and served["run_id"] == run["id"] and served["status"] == report["status"]
    assert served["feasibility"] == report["feasibility"] and served["descriptive_sweep"] == report["descriptive_sweep"]
    assert client.get("/api/v1/benchmarks/nested-cv", params={"result_id": "res_missing"}, headers=auth("alice")).json()["available"] is False
