"""Workflow ``data.dataset_qc``: quality control of a registered single-cell dataset (AnnData)."""
from __future__ import annotations

from typing import Any

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_json
from modules.domain_01_biological_data.config import defaults
from modules.domain_01_biological_data.loading import load_anndata

RESULT_TYPE = "dataset_qc"
LIMITATIONS = ["Quality control checks structure and counts; it cannot detect mislabelled samples or batch effects."]


def step_dataset_qc(ctx: StepContext) -> dict[str, Any]:
    """Counts, labels, groups and genes checked; a failed dataset stops the workflow so nothing is trained on it."""
    from genesis_x_data.quality import run_anndata_qc

    adata, ref, data_path = load_anndata(ctx.factory, ctx.inputs["dataset_version_id"], (ctx.param("label_column"), ctx.param("group_column")))
    report = run_anndata_qc(adata, label_column=ctx.param("label_column"), group_column=ctx.param("group_column"),
                            cell_type_column=ctx.param("cell_type_column") if ctx.param("cell_type_column") in adata.obs.columns else None,
                            gene_column=ctx.param("gene_column"))
    path = write_json(ctx.workdir / "qc-report.json", report)
    passport = build_passport(inputs=[data_path], outputs=[path], configuration={k: ctx.param(k) for k in defaults("data.dataset_qc")}, limitations=LIMITATIONS,
                              establishes=["Whether the dataset has the structure an analysis needs (labels, biological units, genes, counts)."],
                              does_not_establish=["That the biology in the dataset is correct or representative."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    if report["status"] == "failed":
        raise ReadinessError("Dataset failed quality control; see qc-report.json.", details={"issues": report["issues"]})
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary={"status": report["status"], "issues": report["issues"], "warnings": report["warnings"]}, lineage={"dataset": ref})
    return {"qc_status": report["status"], "warnings": report["warnings"], "dataset": ref}


def register() -> None:
    register_workflow(WorkflowDef(
        id="data.dataset_qc", version="1.0", title="Dataset quality control (AnnData)", module="data",
        required_inputs={"dataset_version_id": "Registered dataset version to check."},
        default_parameters=defaults("data.dataset_qc"),
        steps=(StepDef("quality_control", step_dataset_qc),),
        description="Checks a registered H5AD before any domain analyses it: counts, label and group columns, genes, cell types.",
    ))
