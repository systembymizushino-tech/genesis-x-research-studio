"""AGE-X workflows registered with the workflow engine.

Inputs reference a registered dataset version (never a bare path), so every
result traces back to a checksummed dataset with recorded permitted uses.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from genesis_x_core.contracts import Role
from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_governance.permissions import Principal
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.aging.age_x import STANDARD_LIMITATIONS, TASK_AGE_STAGE

COMMON_PARAMETERS = {"label_column": "development_stage", "group_column": "donor_id", "gene_column": "feature_name", "cell_type_column": "cell_type", "max_features": 500, "seed": 42}
DATASET_INPUT = {"dataset_version_id": "Registered dataset version (H5AD with raw counts) to analyse."}


def artifacts_root() -> Path:
    return Path(os.getenv("GENESIS_ARTIFACTS_ROOT", "var/artifacts")).expanduser().resolve()


def _requester(ctx: StepContext) -> Principal:
    return Principal(ctx.requested_by, Role(ctx.requested_by_role))


def _dataset(ctx: StepContext) -> tuple[Path, dict[str, Any]]:
    from genesis_x_data.registry import get_version, resolve_version_path, verify_checksum

    with session_scope(ctx.factory) as session:
        version = get_version(session, ctx.inputs["dataset_version_id"])
        check = verify_checksum(version)
        if version.checksum_sha256 and not check.get("verified"):
            raise ReadinessError("Dataset file does not match its registered checksum; refusing to analyse it.", details=check)
        path = resolve_version_path(version)
        ref = {"dataset_version_id": version.id, "dataset_id": version.dataset_id, "version": version.version, "uri": version.uri, "sha256": version.checksum_sha256}
    return path, ref


def _load(ctx: StepContext) -> tuple[Any, dict[str, Any], Path]:
    from genesis_x_data.ingestion import open_h5ad_readonly

    path, ref = _dataset(ctx)
    adata, description = open_h5ad_readonly(path)
    for column in (ctx.param("label_column"), ctx.param("group_column")):
        if column not in adata.obs.columns:
            raise ReadinessError(f"Column '{column}' not found in obs.", details={"available": description["observation_columns"]})
    return adata, ref | {"description": description}, path


# ---------------------------------------------------------------- step functions

def step_quality_control(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.quality import run_anndata_qc

    adata, ref, _ = _load(ctx)
    report = run_anndata_qc(adata, label_column=ctx.param("label_column"), group_column=ctx.param("group_column"),
                            cell_type_column=ctx.param("cell_type_column") if ctx.param("cell_type_column") in adata.obs.columns else None,
                            gene_column=ctx.param("gene_column"))
    path = write_json(ctx.workdir / "qc-report.json", report)
    if report["status"] == "failed":
        raise ReadinessError("Dataset failed quality control; see qc-report.json.", details={"issues": report["issues"]})
    record_result(ctx, result_type="dataset_qc", path=path, summary={"status": report["status"], "issues": report["issues"], "warnings": report["warnings"]}, lineage={"dataset": ref})
    return {"qc_status": report["status"], "warnings": report["warnings"], "dataset": ref}


def step_train(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.ingestion import feature_names
    from modules.aging.age_x.model import save_artifact, train_stage_classifier

    adata, ref, data_path = _load(ctx)
    artifact, report, cells = train_stage_classifier(
        adata.X, adata.obs[ctx.param("label_column")].astype(str).tolist(), adata.obs[ctx.param("group_column")].astype(str).tolist(),
        feature_names(adata, ctx.param("gene_column")), task=TASK_AGE_STAGE, label_column=ctx.param("label_column"), dataset_ref=ref,
        cell_ids=adata.obs_names.astype(str).tolist(), max_features=int(ctx.param("max_features")), seed=int(ctx.param("seed")),
    )
    version_label = ctx.param("model_version") or f"r{ctx.run_id[-10:]}"
    artifact["training"]["workflow_run_id"] = ctx.run_id
    artifact_path = save_artifact(artifact, artifacts_root() / "age_x" / f"aging-stage-{version_label}.joblib")
    report_path = write_json(ctx.workdir / "training-report.json", report)
    cells_path = write_csv(ctx.workdir / "heldout-cell-predictions.csv", cells)
    passport = build_passport(
        inputs=[data_path], outputs=[artifact_path, report_path, cells_path],
        configuration={k: ctx.param(k) for k in COMMON_PARAMETERS}, random_seeds={"split_and_model": int(ctx.param("seed"))},
        evaluation_splits=[{"train_donors": report["train_donors"], "heldout_donors": report["heldout_donors"]}],
        limitations=report["limitations"], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
        establishes=["How well recorded age-stage labels of the held-out donors are recovered under this split."],
        does_not_establish=["Biological age", "Senescence state", "Causal aging mechanisms", "Generalization to other tissues, cohorts or species"],
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type="age_x_training_report", path=report_path, summary={"donor_level": report["donor_level_metrics"], "baseline": report["baseline"]}, lineage={"dataset": ref})
    return {"artifact_path": str(artifact_path), "version": version_label, "report": {k: report[k] for k in ("protocol", "train_donors", "heldout_donors", "classes", "cell_level_metrics", "donor_level_metrics", "baseline", "calibration", "limitations")}, "dataset": ref}


def step_register_model(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.provenance import environment_snapshot
    from genesis_x_models.registry import record_evaluation, register_model, register_version, transition

    trained = ctx.upstream["train_and_evaluate"]
    report = trained["report"]
    principal = _requester(ctx)
    with session_scope(ctx.factory) as session:
        model = register_model(session, principal, {"name": ctx.param("model_name", "age-x-stage-classifier"), "module": "aging", "task": TASK_AGE_STAGE,
                                                     "intended_use": "Research only: classify recorded chronological age-stage labels from single-cell expression."})
        version = register_version(session, principal, model.id, {
            "version": trained["version"], "artifact_path": trained["artifact_path"],
            "configuration": {k: ctx.param(k) for k in COMMON_PARAMETERS} | {"workflow_run_id": ctx.run_id},
            "training_data": [trained["dataset"]["dataset_version_id"]], "dependencies": environment_snapshot()["packages"],
            "inference_contract": {"input": "gene -> log1p(CPM) for every selected feature", "expression_scale": "log1p_cpm", "classes": report["classes"]},
            "limitations": report["limitations"],
        })
        record_evaluation(session, principal, version.id, {
            "protocol": report["protocol"], "split_strategy": "one held-out donor per class (single split)",
            "leakage_controls": ["donor-held-out split", "variance filter, feature selection and scaling fitted on training donors only"],
            "baseline": report["baseline"], "metrics": {"cell_level": report["cell_level_metrics"], "donor_level": report["donor_level_metrics"], "calibration": report["calibration"]},
            "independent": False, "limitations": report["limitations"], "workflow_run_id": ctx.run_id,
        })
        transition(session, principal, version.id, "evaluated", rationale="Internal donor-held-out evaluation recorded by the training workflow.")
        version_id = version.id
    return {"model_version_id": version_id, "lifecycle": "evaluated", "note": "Approval for use requires a different reviewer and an independent evaluation."}


def step_all_donor_splits(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.ingestion import feature_names
    from modules.aging.age_x.evaluation import evaluate_all_donor_splits

    adata, ref, data_path = _load(ctx)
    out = evaluate_all_donor_splits(adata.X, adata.obs[ctx.param("label_column")].astype(str).tolist(), adata.obs[ctx.param("group_column")].astype(str).tolist(),
                                    feature_names(adata, ctx.param("gene_column")), cell_ids=adata.obs_names.astype(str).tolist(),
                                    max_features=int(ctx.param("max_features")), seed=int(ctx.param("seed")))
    report = out["report"] | {"dataset_ref": ref}
    paths = [write_json(ctx.workdir / "all-donor-report.json", report), write_csv(ctx.workdir / "all-donor-folds.csv", out["folds"]),
             write_csv(ctx.workdir / "all-donor-cell-predictions.csv", out["cells"]), write_csv(ctx.workdir / "all-donor-donor-predictions.csv", out["donors"])]
    passport = build_passport(inputs=[data_path], outputs=paths, configuration={k: ctx.param(k) for k in COMMON_PARAMETERS}, random_seeds={"model": int(ctx.param("seed"))},
                              limitations=report["limitations"], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type="age_x_all_donor_evaluation", path=paths[0], summary={"donor_level": report["donor_level_fold_metrics"], "cell_level": report["cell_level_fold_metrics"]}, lineage={"dataset": ref})
    return {"folds": report["protocol"]["folds"], "donor_level_fold_metrics": report["donor_level_fold_metrics"], "cell_level_fold_metrics": report["cell_level_fold_metrics"]}


def _pseudobulk_profiles(ctx: StepContext) -> tuple[dict[str, Any], list[str], dict[str, Any], Path]:
    from genesis_x_data.ingestion import feature_names
    from modules.aging.age_x.evaluation import pseudobulk

    adata, ref, data_path = _load(ctx)
    column = ctx.param("cell_type_column")
    if column not in adata.obs.columns:
        raise ReadinessError(f"Cell-type column '{column}' not found.")
    bulk = pseudobulk(adata.X, adata.obs[ctx.param("label_column")].astype(str).tolist(), adata.obs[ctx.param("group_column")].astype(str).tolist(),
                      adata.obs[column].astype(str).tolist(), cell_type=ctx.param("cell_type"))
    return bulk, feature_names(adata, ctx.param("gene_column")), ref, data_path


def step_pseudobulk_loo(ctx: StepContext) -> dict[str, Any]:
    from modules.aging.age_x.evaluation import pseudobulk_leave_one_donor_out

    bulk, names, ref, data_path = _pseudobulk_profiles(ctx)
    out = pseudobulk_leave_one_donor_out(bulk["profiles"], bulk["labels"], bulk["donors"], names, max_features=int(ctx.param("max_features")), seed=int(ctx.param("seed")))
    limitations = [*STANDARD_LIMITATIONS, "Few donors: results are highly uncertain.", "Pseudobulk profiles may still reflect technical and biological confounding."]
    report = {"status": "completed_exploratory_pseudobulk_evaluation", "cell_type": ctx.param("cell_type"), "n_cells": bulk["n_cells"], "donors": bulk["table"],
              "cross_validation": "leave-one-donor-out; transforms fitted within each training fold", "metrics": out["metrics"], "predictions": out["predictions"],
              "dataset_ref": ref, "limitations": limitations}
    paths = [write_json(ctx.workdir / "pseudobulk-report.json", report), write_csv(ctx.workdir / "pseudobulk-donors.csv", bulk["table"]), write_csv(ctx.workdir / "pseudobulk-predictions.csv", out["predictions"])]
    passport = build_passport(inputs=[data_path], outputs=paths, configuration={k: ctx.param(k) for k in (*COMMON_PARAMETERS, "cell_type")}, limitations=limitations, workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type="age_x_pseudobulk_evaluation", path=paths[0], summary=out["metrics"], lineage={"dataset": ref})
    return {"metrics": out["metrics"], "n_donors": len(bulk["donors"])}


def step_gene_stability(ctx: StepContext) -> dict[str, Any]:
    from modules.aging.age_x.evaluation import gene_stability_audit

    bulk, names, ref, data_path = _pseudobulk_profiles(ctx)
    out = gene_stability_audit(bulk["profiles"], bulk["labels"], bulk["donors"], names, top_k=int(ctx.param("max_features")))
    report = {"status": "completed_gene_stability_audit", "cell_type": ctx.param("cell_type"), **out["summary"], "folds": out["folds"], "dataset_ref": ref}
    paths = [write_json(ctx.workdir / "gene-stability-report.json", report), write_csv(ctx.workdir / "gene-stability.csv", out["frequency"]),
             write_csv(ctx.workdir / "selected-genes-by-fold.csv", out["selections"]), write_csv(ctx.workdir / "gene-stability-folds.csv", out["folds"])]
    passport = build_passport(inputs=[data_path], outputs=paths, configuration={k: ctx.param(k) for k in (*COMMON_PARAMETERS, "cell_type")}, limitations=out["summary"]["limitations"], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type="age_x_gene_stability_audit", path=paths[0], summary={k: v for k, v in out["summary"].items() if k != "limitations"}, lineage={"dataset": ref})
    return {k: v for k, v in out["summary"].items() if k != "limitations"}


# ---------------------------------------------------------------- registration

def register() -> None:
    register_workflow(WorkflowDef(
        id="aging.train_stage_classifier", version="1.0", title="Train and evaluate the AGE-X age-stage classifier", module="aging",
        required_inputs=DATASET_INPUT, default_parameters=COMMON_PARAMETERS | {"model_name": "age-x-stage-classifier", "model_version": None},
        steps=(StepDef("quality_control", step_quality_control, description="Read-only QC: columns, identifiers, counts, donors per class, composition"),
               StepDef("train_and_evaluate", step_train, depends_on=("quality_control",), description="Donor-held-out training, baseline, calibration, passport"),
               StepDef("register_model", step_register_model, depends_on=("train_and_evaluate",), description="Register artifact, record evaluation, mark evaluated")),
        description="Reproduces the pre-rebuild v2 protocol on a registered dataset version.",
    ))
    register_workflow(WorkflowDef(
        id="aging.evaluate_all_donor_splits", version="1.0", title="All one-donor-per-class held-out splits", module="aging",
        required_inputs=DATASET_INPUT, default_parameters=COMMON_PARAMETERS,
        steps=(StepDef("quality_control", step_quality_control), StepDef("evaluate", step_all_donor_splits, depends_on=("quality_control",))),
        estimated_cost_units=10.0,
    ))
    register_workflow(WorkflowDef(
        id="aging.pseudobulk_evaluation", version="1.0", title="Cell-type pseudobulk, leave-one-donor-out", module="aging",
        required_inputs=DATASET_INPUT, default_parameters=COMMON_PARAMETERS | {"cell_type": "hepatocyte"},
        steps=(StepDef("quality_control", step_quality_control), StepDef("evaluate", step_pseudobulk_loo, depends_on=("quality_control",))),
    ))
    register_workflow(WorkflowDef(
        id="aging.gene_stability_audit", version="1.0", title="Feature-selection stability across leave-one-donor-out folds", module="aging",
        required_inputs=DATASET_INPUT, default_parameters=COMMON_PARAMETERS | {"cell_type": "hepatocyte"},
        steps=(StepDef("quality_control", step_quality_control), StepDef("audit", step_gene_stability, depends_on=("quality_control",))),
    ))
