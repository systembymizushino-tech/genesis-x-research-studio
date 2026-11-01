"""Domain 18 workflows registered with the workflow engine."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_18_model_reliability.config import defaults

WORKFLOW_ID = "reliability.nested_cv"
RESULT_TYPE = "reliability_nested_cv_report"
DATASET_INPUT = {"dataset_version_id": "Registered dataset version (H5AD with raw counts) to analyse."}


def step_quality_control(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.workflows import step_dataset_qc

    return step_dataset_qc(ctx)


def step_evaluate(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.errors import ReadinessError
    from genesis_x_data.ingestion import feature_names
    from modules.domain_01_biological_data.loading import load_anndata
    from modules.domain_02_age_x.evaluation import pseudobulk
    from modules.domain_18_model_reliability.nested_cv import LIMITATIONS, effective_sample_size, evaluate, recorded_references

    adata, ref, data_path = load_anndata(ctx.factory, ctx.inputs["dataset_version_id"], (ctx.param("label_column"), ctx.param("group_column")))
    column = ctx.param("cell_type_column")
    if column not in adata.obs.columns:
        raise ReadinessError(f"Cell-type column '{column}' not found.")
    bulk = pseudobulk(adata.X, adata.obs[ctx.param("label_column")].astype(str).tolist(), adata.obs[ctx.param("group_column")].astype(str).tolist(),
                      adata.obs[column].astype(str).tolist(), cell_type=ctx.param("cell_type"))
    names = feature_names(adata, ctx.param("gene_column"))
    settings = {k: ctx.param(k) for k in ("seed", "cell_type", "cell_type_column", "label_column", "group_column", "gene_column")} | {"max_features": int(ctx.param("fixed_max_features"))}
    references = recorded_references(ctx.factory, ctx.inputs["dataset_version_id"], settings, ctx.param("reference_run_ids"))
    out = evaluate(bulk, names, fixed_max_features=int(ctx.param("fixed_max_features")), sweep_max_features=ctx.param("sweep_max_features"),
                   seed=int(ctx.param("seed")), selection_metric=ctx.param("selection_metric"), references=references)
    report = {"status": out["status"], "cell_type": ctx.param("cell_type"), "dataset_ref": ref, "effective_sample_size": effective_sample_size(bulk),
              "donors": bulk["table"], **{k: v for k, v in out.items() if k != "status"}}
    fixed, sweep = out["fixed_configuration_check"], out["descriptive_sweep"]
    sweep_rows = [{"max_features": s["params"]["max_features"], "balanced_accuracy": s["metrics"]["balanced_accuracy"], "accuracy": s["metrics"]["accuracy"],
                   **{f"recall[{c}]": r for c, r in s["metrics"]["per_class_recall"].items()}, "descriptive_only": True, "selection_permitted": False} for s in sweep["settings"]]
    paths = [
        write_json(ctx.workdir / "nested-cv-report.json", report),
        write_csv(ctx.workdir / "fold-plan.csv", _plan_rows(out["feasibility"]["nested"])),
        write_csv(ctx.workdir / "fixed-setting-predictions.csv", fixed["predictions"]),
        write_csv(ctx.workdir / "descriptive-sweep.csv", sweep_rows),
        write_csv(ctx.workdir / "donors.csv", bulk["table"]),
    ]
    configuration = {k: ctx.param(k) for k in defaults(WORKFLOW_ID)}
    passport = build_passport(
        inputs=[data_path], outputs=paths, configuration=configuration, random_seeds={"model": int(ctx.param("seed"))},
        evaluation_splits=[{"design": "leave_one_donor_out", "outer_folds": len(out["feasibility"]["single_level"]["outer"])}],
        limitations=LIMITATIONS,
        establishes=["Which donor-level fold designs are feasible for this dataset, with every fold assignment.",
                     "Whether the recorded fixed-setting pseudobulk evaluation is reproduced by a separate evaluation loop."],
        does_not_establish=["Independent scientific replication: the fixed-setting check uses the same data and Domain 02's model-fitting code.",
                            "Which gene count is best: the sweep is descriptive and selects nothing.", "Biological age or any causal mechanism."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"status": out["status"], "fixed_check_status": fixed["status"], "n_recorded_runs_compared": fixed["n_recorded_runs_compared"],
               "fixed_setting_metrics": fixed["metrics"], "infeasible_outer_folds": len(out["feasibility"]["infeasible_outer_folds"]),
               "nested_metrics": out["nested"]["metrics"] if out["nested"] else None}
    record_result(ctx, result_type=RESULT_TYPE, path=paths[0], summary=summary, lineage={"dataset": ref, "compared_runs": [c["reference_run_id"] for c in fixed["comparisons"]]})
    return summary


def _plan_rows(plan: dict[str, Any]) -> list[dict[str, Any]]:
    def fmt(counts: dict[str, int]) -> str:
        return "; ".join(f"{k}={v}" for k, v in counts.items())

    labels = plan["group_labels"]
    rows = []
    for f in plan["outer"]:
        rows.append({"outer_fold": f["index"], "inner_fold": "", "held_out_donors": "|".join(f["heldout_groups"]), "held_out_classes": "|".join(f["heldout_classes"]),
                     "training_donors": "|".join(f["train_groups"]), "training_donors_per_class": fmt(f["train_groups_per_class"]), "feasible": f["feasible"], "reasons": "|".join(f["reasons"])})
        for i in f["inner"]:
            rows.append({"outer_fold": f["index"], "inner_fold": i["index"], "held_out_donors": "|".join(i["validation_groups"]),
                         "held_out_classes": "|".join(sorted({labels[g] for g in i["validation_groups"]})), "training_donors": "|".join(i["train_groups"]),
                         "training_donors_per_class": fmt(i["train_groups_per_class"]), "feasible": i["feasible"], "reasons": "|".join(i["reasons"])})
    return rows


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW_ID, version="1.0", title="Donor-level nested cross-validation with feasibility planning (AGE-X pseudobulk)", module="reliability",
        required_inputs=DATASET_INPUT, default_parameters=defaults(WORKFLOW_ID),
        steps=(StepDef("quality_control", step_quality_control, description="Read-only QC: columns, identifiers, counts, donors per class"),
               StepDef("evaluate", step_evaluate, depends_on=("quality_control",),
                       description="Fold plan and feasibility, fixed-setting reproducibility check, descriptive sweep, nested tuning when feasible")),
        description="Plans nested leave-one-donor-out, reports infeasible designs instead of skipping folds, rechecks the recorded fixed 500-gene result, "
                    "and sweeps gene counts descriptively.",
        estimated_cost_units=2.0,
    ))
