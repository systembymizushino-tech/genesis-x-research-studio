"""Workflow ``aging.methylation_clock``: an elastic-net epigenetic clock with nested, held-out evaluation.

Reads the matrix cached by the newest successful ``data.methylation_qc`` run of the input dataset version
(so the clock only ever sees data that passed QC), verifies the cache against its recorded checksums
when the QC run recorded them, and writes the out-of-fold predictions, the clock's error against a
mean-age baseline, acceleration by sex and recruitment site, an ethnicity transfer check, CpG selection
stability across folds and the final model's coefficients.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_02_age_x.config import defaults

WORKFLOW = "aging.methylation_clock"
RESULT = "aging_methylation_clock"
DATASET_INPUT = {"dataset_version_id": "Registered DNA methylation series matrix that has passed data.methylation_qc."}


def _qc_cache(ctx: StepContext) -> tuple[Path, dict[str, Any]]:
    from genesis_x_provenance import resolve_uri
    from genesis_x_provenance.core import sha256_file
    from modules.domain_01_biological_data.service import latest

    with session_scope(ctx.factory) as session:
        qc = latest(session, "methylation_qc", dataset_version_id=ctx.inputs["dataset_version_id"])
    if not qc:
        raise ReadinessError("This dataset version has no successful methylation QC. Run: genesis-x run data.methylation_qc --dataset <name>")
    if qc.get("qc_status") == "failed":
        raise ReadinessError("The newest methylation QC of this version failed; the clock will not use it.")
    folder = resolve_uri(f"results://{qc['run_id']}/{qc['cache']['folder']}")
    if not (folder / "beta.npy").is_file():
        raise ReadinessError(f"The QC run's cached matrix is missing ({folder.name}). Rerun data.methylation_qc.")
    recorded = (qc.get("cache") or {}).get("sha256") or {}
    for name, want in recorded.items():
        if sha256_file(folder / name) != want:
            raise ReadinessError(f"The cached {name} changed since the QC run; rerun data.methylation_qc.")
    return folder, {"qc_run": qc["run_id"], "qc_result": qc["result_id"], "matrix_verified": bool(recorded), "age_column": qc.get("age_column"),
                    "dataset_ref": qc.get("dataset_ref")}


def step_gate(ctx: StepContext) -> dict[str, Any]:
    folder, info = _qc_cache(ctx)
    if not info["age_column"]:
        raise ReadinessError("The QC report found no numeric age column in the sample characteristics.")
    return {"qc_run": info["qc_run"], "matrix_verified": info["matrix_verified"], "age_column": info["age_column"]}


def step_clock(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.methylation import load_cache
    from modules.domain_02_age_x import clock as C

    folder, info = _qc_cache(ctx)
    data = load_cache(folder)
    B, samples, probes = data["beta"], data["samples"], data["probes"]
    age = np.asarray([float(s[info["age_column"]]) for s in samples])
    ids = [s["geo_accession"] for s in samples]
    p = {k: ctx.param(k) for k in defaults(WORKFLOW)}
    common = {"top_k": int(p["top_k"]), "max_missing": float(p["max_probe_missing"]), "l1_ratio": float(p["l1_ratio"]), "n_alphas": int(p["n_alphas"])}
    nested = C.nested_clock(B, age, outer_folds=int(p["outer_folds"]), inner_folds=int(p["inner_folds"]), seed=int(p["seed"]), log=ctx.log,
                            cancelled=ctx.check_cancelled, **common)
    oof = nested["oof"]
    baseline = np.empty_like(age)
    for f in range(int(p["outer_folds"])):
        baseline[nested["folds"] == f] = age[nested["folds"] != f].mean()
    acc = C.acceleration(age, oof)
    col = lambda key: [str(s.get(key, "unknown")) for s in samples]  # noqa: E731
    by = {}
    for label, key in (("sex", p["sex_column"]), ("site", p["batch_column"]), ("group", p["group_column"])):
        if key and all(key in s for s in samples):
            by[label] = {"column": key, "raw": C.compare_groups(acc["raw"], col(key)), "adjusted": C.compare_groups(acc["adjusted"], col(key)),
                         "error": {lv: C.metrics(age[np.asarray(col(key)) == lv], oof[np.asarray(col(key)) == lv]) for lv in sorted(set(col(key)))}}
    transfer = []
    gkey = p["group_column"]
    if gkey and all(gkey in s for s in samples):
        g = np.asarray(col(gkey))
        for train_level in sorted(set(g)):
            train, test = np.flatnonzero(g == train_level), np.flatnonzero(g != train_level)
            if len(train) < 50 or len(test) < 20:
                transfer.append({"train_on": train_level, "test_on": sorted(set(g[test])), "n_train": int(len(train)), "skipped": True,
                                 "reason": f"{len(train)} samples to train on and {len(test)} to test; need at least 50 and 20"})
                continue
            ctx.log(f"transfer: train on {train_level}")
            model = C.fit(B, train, age[train], inner_folds=int(p["inner_folds"]), seed=int(p["seed"]), **common)
            pred = C.predict(model, B, test)
            transfer.append({"train_on": train_level, "test_on": sorted(set(g[test])), "n_train": int(len(train)), "n_cpgs": int(len(model["probes"])),
                             **C.metrics(age[test], pred)})
    ctx.check_cancelled()
    ctx.log("final model on all samples")
    final = C.fit(B, np.arange(len(age)), age, inner_folds=int(p["inner_folds"]), seed=int(p["seed"]), **common)
    order = np.argsort(-np.abs(final["coef"]))
    coefficients = [{"cpg": probes[int(final["probes"][i])], "coef": float(final["coef"][i]), "r_with_age": float(final["screen_r"][int(final["probes"][i])]),
                     "folds_selected": int(nested["selection_counts"].get(int(final["probes"][i]), 0))} for i in order]
    top_r = np.argsort(-np.abs(final["screen_r"]))[:25]
    counts = np.asarray(list(nested["selection_counts"].values()))
    report = {
        "status": "completed_methylation_clock", "dataset_ref": info["dataset_ref"], "qc_run": info["qc_run"], "matrix_verified": info["matrix_verified"],
        "n_samples": int(len(age)), "n_probes": int(B.shape[0]), "age": {"min": float(age.min()), "median": float(np.median(age)), "max": float(age.max())},
        "design": {"outer_folds": int(p["outer_folds"]), "inner_folds": int(p["inner_folds"]), "stratified_by": "age decile",
                   "screen_inside_training": True, **{k: p[k] for k in ("top_k", "l1_ratio", "n_alphas", "seed")}},
        "metrics": C.metrics(age, oof), "baseline": C.metrics(age, baseline) | {"note": "predicts each fold's training mean age"},
        "calibration": {"slope_predicted_on_actual": acc["slope"], "intercept": acc["intercept"],
                        "note": "A slope below 1 means old people are predicted too young and young people too old (shrinkage towards the mean)."},
        "per_fold": nested["per_fold"], "acceleration_by": by, "transfer": transfer,
        "stability": {"cpgs_ever_selected": int(len(counts)), "selected_in_every_fold": int((counts == int(p["outer_folds"])).sum()),
                      "selected_in_half_or_more": int((counts >= int(p["outer_folds"]) / 2).sum())},
        "final_model": {"n_cpgs": int(len(final["probes"])), "alpha": final["alpha"], "intercept": final["intercept"], "n_usable_probes": final["n_usable"],
                        "top": coefficients[:60]},
        "most_correlated": [{"cpg": probes[int(i)], "r": float(final["screen_r"][int(i)])} for i in top_r],
        "predictions": [{"sample": ids[i], "age": float(age[i]), "predicted": float(oof[i]), "acceleration": float(acc["raw"][i]),
                         "adjusted_acceleration": float(acc["adjusted"][i]), "fold": int(nested["folds"][i]),
                         **{k: samples[i].get(k) for k in (p["sex_column"], p["batch_column"], p["group_column"]) if k}} for i in range(len(age))],
        "limitations": C.LIMITATIONS,
    }
    out = write_json(ctx.workdir / "clock-report.json", report)
    coef_csv = write_csv(ctx.workdir / "clock-coefficients.csv", [{"cpg": "(intercept)", "coef": final["intercept"], "r_with_age": "", "folds_selected": ""}, *coefficients])
    pred_csv = write_csv(ctx.workdir / "clock-predictions.csv", report["predictions"])
    passport = build_passport(
        inputs=[folder / "beta.npy", folder / "samples.json"], outputs=[out, coef_csv, pred_csv], configuration=p | {"upstream": {"methylation_qc_run": info["qc_run"]}}, random_seeds={"folds": int(p["seed"])},
        evaluation_splits=[{"design": "nested", "outer_folds": int(p["outer_folds"]), "inner_folds": int(p["inner_folds"]), "screening": "inside training folds"}],
        limitations=C.LIMITATIONS,
        establishes=["How accurately blood methylation at a few hundred CpGs predicts chronological age in held-out samples of this cohort."],
        does_not_establish=["Biological age or health.", "Accuracy in other tissues, arrays or cohorts.", "That a CpG with a large coefficient is causal."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_samples": report["n_samples"], "mae": report["metrics"]["mae"], "pearson_r": report["metrics"]["pearson_r"], "baseline_mae": report["baseline"]["mae"],
               "final_cpgs": report["final_model"]["n_cpgs"]}
    record_result(ctx, result_type=RESULT, path=out, summary=summary, lineage={"dataset": info["dataset_ref"], "methylation_qc_run": info["qc_run"]})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW, version="1.0", title="Epigenetic age clock (elastic net, nested held-out evaluation)", module="aging",
        required_inputs=DATASET_INPUT, default_parameters=defaults(WORKFLOW),
        steps=(StepDef("qc_gate", step_gate, description="Requires a passed data.methylation_qc run and verifies its cached matrix"),
               StepDef("clock", step_clock, depends_on=("qc_gate",), description="Nested elastic-net clock, acceleration by sex and site, ethnicity transfer, final model, passport")),
        description="Predicts chronological age from blood DNA methylation and reports its held-out error, its bias and which CpGs it relies on.",
        estimated_cost_units=4.0,
    ))
