"""Data schemas for Domain 01 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from genesis_x_core.result_schema import ResultSchema


class DatasetQcReport(ResultSchema):
    """``qc-report.json`` written by ``data.dataset_qc``."""
    status: Literal["passed", "passed_with_warnings", "failed"]
    checks: dict[str, Any]
    issues: list[str]
    warnings: list[str]


class SingleCellAudit(ResultSchema):
    """``audit-report.json`` written by ``data.single_cell_audit``."""
    status: Literal["completed_single_cell_audit"]
    n_cells: int = Field(ge=1)
    cell_qc: dict[str, Any]
    doublets: dict[str, Any]
    batch: dict[str, Any]
    embedding: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


class CompatibilityReport(ResultSchema):
    """``compatibility-report.json`` written by ``data.compatibility``."""
    status: Literal["completed_compatibility"]
    datasets: list[dict[str, Any]] = Field(min_length=1)
    stage_harmonisation: list[dict[str, Any]]
    pairs: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


class HarmonisedPseudobulk(ResultSchema):
    """``pseudobulk-report.json`` written by ``data.harmonised_pseudobulk`` (the matrix is ``harmonised-pseudobulk.h5ad``)."""
    status: Literal["completed_harmonised_pseudobulk"]
    n_profiles: int = Field(ge=1)
    n_genes_shared: int = Field(ge=1)
    groups: list[dict[str, Any]]
    profiles: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


class MethylationQc(ResultSchema):
    """``methylation-qc.json`` written by ``data.methylation_qc``."""
    status: Literal["completed_methylation_qc"]
    qc_status: Literal["passed", "passed_with_warnings", "failed"]
    n_samples: int = Field(ge=1)
    n_probes: int = Field(ge=1)
    samples: list[dict[str, Any]]
    metadata: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {"dataset_qc": DatasetQcReport, "single_cell_audit": SingleCellAudit, "dataset_compatibility": CompatibilityReport,
                  "harmonised_pseudobulk": HarmonisedPseudobulk, "methylation_qc": MethylationQc}
