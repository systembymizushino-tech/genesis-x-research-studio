"""R-1: donor-level nested cross-validation for AGE-X pseudobulk profiles, with strict feasibility planning.

What the workflow does, in order, on one registered dataset version:

1. Builds one pseudobulk profile per donor for one cell type (Domain 02's ``pseudobulk``).
2. Plans nested leave-one-donor-out and reports every outer and inner fold, the donors on each side and the
   donors per class. If any fold cannot keep every class in training, nested tuning is reported as
   infeasible and no nested estimate is produced.
3. Fixed-setting check: reruns the pre-specified 500-gene analysis through ``genesis_x_validation.nested``
   and compares it, prediction by prediction, with recorded ``aging.pseudobulk_evaluation`` runs (read-only).
   This is an independent evaluation-loop check that shares Domain 02's model-fitting implementation; it is
   not an independent scientific replication.
4. Descriptive sweep over the configured gene counts: every setting is reported, none is selected.
5. Nested tuning, only when the plan is feasible.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.nested import (
    group_cv_fixed,
    group_cv_sweep,
    nested_group_cv,
    plan_group_cv,
    plan_nested_group_cv,
)

FIXED_CHECK_DESCRIPTION = (
    "Independent evaluation-loop check: the fold assignment, outer leave-one-donor-out loop and metrics are computed by "
    "genesis_x_validation.nested, separately from Domain 02's pseudobulk_leave_one_donor_out. It shares Domain 02's pseudobulk "
    "construction and model-fitting implementation (log1p_cpm, fit_pipeline, pipeline_transform) and the same data. It verifies "
    "that the recorded computation is reproducible; it is not an independent scientific replication."
)
SWEEP_NOTE = (
    "Descriptive only. Every gene count is scored on the same held-out donors; selecting the best setting from this table would be "
    "optimistically biased, so no setting is selected or promoted."
)
LIMITATIONS = [
    "Nine donors (4, 3 and 2 per stage in the TMS liver hepatocyte data): every estimate is highly uncertain.",
    "Nested leave-one-donor-out needs at least 3 donors in every class; with 2 donors in one stage, nested tuning is infeasible.",
    "Even in feasible folds, some training sets contain a single donor of a class.",
    "Leave-one-donor-out folds share training donors; their spread understates uncertainty.",
    "Predicts recorded chronological age-stage labels, not biological age.",
    "Exploratory evaluation, not a performance claim.",
]
COMPARED_SETTINGS = ("max_features", "seed", "cell_type", "cell_type_column", "label_column", "group_column", "gene_column")


def age_x_fit_predict(feature_names: Sequence[object]):
    """``fit_predict`` for the engine: every fitted transform runs on the training rows it is given."""
    from genesis_x_data.harmonization import normalize_gene_names
    from modules.domain_02_age_x.model import fit_pipeline, log1p_cpm, pipeline_transform

    names = normalize_gene_names(feature_names)

    def fit_predict(X_train: Any, y_train: np.ndarray, X_eval: Any, params: dict[str, Any], seed: int) -> list[str]:
        # log1p(CPM) is computed per profile (it has no state learned across samples); it is still applied inside the fold.
        pipe = fit_pipeline(log1p_cpm(X_train), np.asarray(y_train, dtype=object), names, max_features=int(params["max_features"]), seed=seed, center=True)
        return [str(p) for p in pipe["classifier"].predict(pipeline_transform(pipe, log1p_cpm(X_eval)))]

    return fit_predict


def effective_sample_size(bulk: dict[str, Any]) -> dict[str, Any]:
    donors_per_class: dict[str, int] = {}
    cells_per_class: dict[str, int] = {}
    for row in bulk["table"]:
        donors_per_class[row["label"]] = donors_per_class.get(row["label"], 0) + 1
        cells_per_class[row["label"]] = cells_per_class.get(row["label"], 0) + int(row["n_cells"])
    return {"unit_of_analysis": "donor", "n_donors": len(bulk["donors"]), "n_cells": int(bulk["n_cells"]),
            "donors_per_class": dict(sorted(donors_per_class.items())), "cells_per_class": dict(sorted(cells_per_class.items())),
            "note": "Cells are not independent replicates; the donor is the independent unit."}


def compare_with_recorded(rerun: dict[str, Any], recorded: dict[str, Any]) -> dict[str, Any]:
    """Prediction-by-prediction and metric-by-metric comparison with a recorded pseudobulk report."""
    new = {p["group_id"]: p for p in rerun["predictions"]}
    old = {p["donor_id"]: p for p in recorded.get("predictions", [])}
    differences = []
    for donor in sorted(set(new) | set(old)):
        a, b = old.get(donor), new.get(donor)
        if a is None or b is None:
            differences.append({"donor_id": donor, "field": "presence", "recorded": a is not None, "rerun": b is not None})
            continue
        for field in ("observed_label", "predicted_label"):
            if a[field] != b[field]:
                differences.append({"donor_id": donor, "field": field, "recorded": a[field], "rerun": b[field]})
    metric_differences = []
    rm, nm = recorded.get("metrics", {}), rerun["metrics"]
    for key in ("n", "accuracy", "balanced_accuracy"):
        if key not in rm or not np.isclose(float(rm[key]), float(nm[key]), rtol=0, atol=1e-12):
            metric_differences.append({"metric": key, "recorded": rm.get(key), "rerun": nm[key]})
    for cls in sorted(set(rm.get("per_class_recall", {})) | set(nm["per_class_recall"])):
        a, b = rm.get("per_class_recall", {}).get(cls), nm["per_class_recall"].get(cls)
        if a is None or b is None or not np.isclose(float(a), float(b), rtol=0, atol=1e-12):
            metric_differences.append({"metric": f"per_class_recall[{cls}]", "recorded": a, "rerun": b})
    return {"predictions_identical": not differences, "prediction_differences": differences,
            "metrics_identical": not metric_differences, "metric_differences": metric_differences}


def recorded_references(factory: Any, dataset_version_id: str, settings: dict[str, Any], reference_run_ids: Sequence[str] | None) -> list[dict[str, Any]]:
    """Recorded ``aging.pseudobulk_evaluation`` results to compare against, read-only, each with its stored checksum re-verified."""
    from sqlalchemy import select

    from genesis_x_core.storage.db import session_scope
    from genesis_x_core.storage.orm import Result, WorkflowRun
    from genesis_x_provenance import resolve_uri
    from genesis_x_provenance.core import sha256_file

    out = []
    with session_scope(factory) as session:
        stmt = select(WorkflowRun).where(WorkflowRun.workflow_id == "aging.pseudobulk_evaluation", WorkflowRun.state == "succeeded").order_by(WorkflowRun.created_at)
        runs = list(session.scalars(stmt))
        if reference_run_ids:
            wanted = set(reference_run_ids)
            runs = [r for r in runs if r.id in wanted]
            missing = sorted(wanted - {r.id for r in runs})
            if missing:
                raise ReadinessError("Reference run(s) not found among succeeded aging.pseudobulk_evaluation runs.", details={"missing": missing})
        for run in runs:
            if (run.inputs or {}).get("dataset_version_id") != dataset_version_id:
                continue
            differences = {k: {"recorded": (run.parameters or {}).get(k), "rerun": settings[k]} for k in COMPARED_SETTINGS if (run.parameters or {}).get(k) != settings[k]}
            if differences and not reference_run_ids:
                continue  # automatic selection compares like with like only
            result = session.scalars(select(Result).where(Result.run_id == run.id, Result.result_type == "age_x_pseudobulk_evaluation")).first()
            entry: dict[str, Any] = {"reference_run_id": run.id, "recorded_at": run.created_at.isoformat() if run.created_at else None,
                                     "settings_match": not differences, "settings_differences": differences}
            if result is None or not result.payload_uri:
                out.append(entry | {"status": "recorded_report_missing"})
                continue
            path = resolve_uri(result.payload_uri)
            entry |= {"payload_uri": result.payload_uri, "payload_sha256": result.payload_sha256}
            if not path.is_file():
                out.append(entry | {"status": "recorded_report_unreachable"})
                continue
            verified = bool(result.payload_sha256) and sha256_file(path) == result.payload_sha256
            entry["payload_sha256_verified"] = verified
            if not verified:
                out.append(entry | {"status": "recorded_report_checksum_mismatch"})
                continue
            out.append(entry | {"status": "loaded", "report": json.loads(path.read_text(encoding="utf-8"))})
    return out


def fixed_check(bulk: dict[str, Any], names: Sequence[object], *, max_features: int, seed: int, references: list[dict[str, Any]]) -> dict[str, Any]:
    rerun = group_cv_fixed(bulk["profiles"], bulk["labels"], bulk["donors"], fit_predict=age_x_fit_predict(names), params={"max_features": int(max_features)},
                           seed=int(seed), unit="donor")
    comparisons = []
    for ref in references:
        entry = {k: v for k, v in ref.items() if k != "report"}
        if ref.get("status") == "loaded":
            entry |= compare_with_recorded(rerun, ref["report"])
        comparisons.append(entry)
    compared = [c for c in comparisons if c.get("status") == "loaded" and c.get("settings_match")]
    if not compared:
        status = "no_recorded_reference"
    elif all(c["predictions_identical"] and c["metrics_identical"] for c in compared):
        status = "matches_all_recorded_runs"
    else:
        status = "mismatch_with_recorded_run"
    return {"description": FIXED_CHECK_DESCRIPTION, "status": status, "params": rerun["params"], "seed": rerun["seed"], "metrics": rerun["metrics"],
            "baseline": rerun["baseline"], "predictions": [{k: v for k, v in p.items() if k != "params"} for p in rerun["predictions"]],
            "n_recorded_runs_compared": len(compared), "comparisons": comparisons}


def evaluate(bulk: dict[str, Any], names: Sequence[object], *, fixed_max_features: int, sweep_max_features: Sequence[int], seed: int,
             selection_metric: str, references: list[dict[str, Any]]) -> dict[str, Any]:
    """The whole R-1 report for one set of pseudobulk profiles."""
    if isinstance(sweep_max_features, (str, bytes)) or not isinstance(sweep_max_features, Sequence):
        raise ValueError("sweep_max_features must be a list of gene counts.")
    grid = [{"max_features": int(k)} for k in sweep_max_features]
    nested_plan = plan_nested_group_cv(bulk["labels"], bulk["donors"])
    single_plan = plan_group_cv(bulk["labels"], bulk["donors"])
    fit_predict = age_x_fit_predict(names)
    fixed = fixed_check(bulk, names, max_features=fixed_max_features, seed=seed, references=references)
    sweep = group_cv_sweep(bulk["profiles"], bulk["labels"], bulk["donors"], fit_predict=fit_predict, grid=grid, seed=int(seed), unit="donor")
    sweep.pop("plan")  # identical to the single-level plan reported once below
    nested = None
    if nested_plan.feasible:
        nested = nested_group_cv(bulk["profiles"], bulk["labels"], bulk["donors"], fit_predict=fit_predict, grid=grid, seed=int(seed),
                                 selection_metric=selection_metric, unit="donor")
        nested.pop("plan")
    status = "completed_nested_evaluation" if nested is not None else "nested_tuning_infeasible"
    infeasible = [{"outer_fold": f.index, "heldout_donors": list(f.heldout_groups), "heldout_classes": list(f.heldout_classes), "reasons": list(f.reasons),
                   "infeasible_inner_folds": [{"inner_fold": i.index, "validation_donors": list(i.validation_groups), "reasons": list(i.reasons)} for i in f.inner if not i.feasible]}
                  for f in nested_plan.outer if not f.feasible]
    return {
        "status": status,
        "selection_metric": selection_metric,
        "secondary_metric": "accuracy",
        "grid": grid,
        "feasibility": {"nested": nested_plan.as_dict(), "single_level": single_plan.as_dict(), "infeasible_outer_folds": infeasible,
                        "explanation": None if nested_plan.feasible else
                        f"{nested_plan.requirement} Donors per class: {nested_plan.groups_per_class}. "
                        f"{len(infeasible)} of {len(nested_plan.outer)} outer folds cannot keep every class in an inner training set, so no nested "
                        "estimate is reported. No folds were skipped."},
        "fixed_configuration_check": fixed,
        "descriptive_sweep": sweep | {"note": SWEEP_NOTE},
        "nested": nested,
        "limitations": LIMITATIONS,
    }
