"""Platform workflows that do not belong to a scientific module."""
from __future__ import annotations

from typing import Any

from genesis_x_core.provenance import code_version, environment_snapshot
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow


def _environment(ctx: StepContext) -> dict[str, Any]:
    return {"environment": environment_snapshot(), "code": code_version()}


def _registry_counts(ctx: StepContext) -> dict[str, Any]:
    from modules.registry import load_catalog

    return {"module_status_counts": load_catalog().counts(), "previous": list(ctx.upstream)}


def _dataset_qc(ctx: StepContext) -> dict[str, Any]:
    from modules.aging.age_x.workflows import step_quality_control

    return step_quality_control(ctx)


def register() -> None:
    register_workflow(WorkflowDef(
        id="system.selfcheck", version="1.0", title="Platform self-check", module="system",
        steps=(StepDef("environment", _environment), StepDef("registry", _registry_counts, depends_on=("environment",))),
        description="Records the environment and module registry; used by end-to-end tests and the dashboard.",
    ))
    register_workflow(WorkflowDef(
        id="data.dataset_qc", version="1.0", title="Dataset quality control (AnnData)", module="data",
        required_inputs={"dataset_version_id": "Registered dataset version to check."},
        default_parameters={"label_column": "development_stage", "group_column": "donor_id", "gene_column": "feature_name", "cell_type_column": "cell_type"},
        steps=(StepDef("quality_control", _dataset_qc),),
    ))
