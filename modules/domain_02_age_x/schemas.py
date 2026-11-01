"""Data schemas for AGE-X results. All metrics are on held-out donors unless named cell-level."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from genesis_x_core.result_schema import ResultSchema


class Metrics(BaseModel):
    model_config = ConfigDict(extra="allow")
    unit: str
    n: int
    accuracy: float
    balanced_accuracy: float
    per_class_recall: dict[str, float]


class TrainingReport(ResultSchema):
    """``training-report.json`` from ``aging.train_stage_classifier``."""
    status: str
    task: str
    n_cells: int
    n_donors: int
    train_donors: list[str]
    heldout_donors: list[str]
    classes: list[str]
    donor_level_metrics: Metrics
    cell_level_metrics: dict[str, Any]
    baseline: dict[str, Any]
    calibration: dict[str, Any]
    seed: int
    limitations: list[str]


class AllDonorReport(ResultSchema):
    """``all-donor-report.json`` from ``aging.evaluate_all_donor_splits``."""
    status: str
    protocol: dict[str, Any]
    donor_level_fold_metrics: dict[str, Any]
    cell_level_fold_metrics: dict[str, Any]
    limitations: list[str]


class PseudobulkReport(ResultSchema):
    """``pseudobulk-report.json`` from ``aging.pseudobulk_evaluation``."""
    status: str
    cell_type: str
    donors: list[Any]
    metrics: Metrics
    predictions: list[dict[str, Any]]
    limitations: list[str]


class GeneStabilityReport(ResultSchema):
    """``gene-stability-report.json`` from ``aging.gene_stability_audit``."""
    status: str
    n_folds: int
    features_selected_per_fold: int
    unique_genes_selected: int
    genes_selected_in_every_fold: int
    folds: list[dict[str, Any]]
    limitations: list[str]


RESULT_SCHEMAS = {
    "age_x_training_report": TrainingReport,
    "age_x_all_donor_evaluation": AllDonorReport,
    "age_x_pseudobulk_evaluation": PseudobulkReport,
    "age_x_gene_stability_audit": GeneStabilityReport,
}
