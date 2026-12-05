"""Data schemas for AGE-X results. All metrics are on held-out donors unless named cell-level."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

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


class MechanismAtlas(ResultSchema):
    """``atlas.json`` from ``aging.mechanism_atlas``: the twelve hallmarks with their evidence layers."""
    status: Literal["completed_mechanism_atlas"]
    hallmarks: list[dict[str, Any]] = Field(min_length=1)
    contexts: list[dict[str, Any]]
    sources: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


class SenescenceScores(ResultSchema):
    """``senescence.json`` from ``aging.senescence_scores``."""
    status: Literal["completed_senescence_scores"]
    sets: list[dict[str, Any]] = Field(min_length=1)
    contexts: list[dict[str, Any]]
    sources: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


class TissueSignatures(ResultSchema):
    """``tissue-signatures.json`` from ``aging.tissue_signatures``."""
    status: Literal["completed_tissue_signatures"]
    de_run: str
    fdr: float = Field(gt=0, lt=1)
    contexts: list[str]
    correlations: list[dict[str, Any]]
    shared: list[dict[str, Any]]
    tissue_specific: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


class MethylationClock(ResultSchema):
    """``clock-report.json`` from ``aging.methylation_clock``: held-out error, bias and the final model."""
    status: Literal["completed_methylation_clock"]
    n_samples: int = Field(ge=1)
    n_probes: int = Field(ge=1)
    design: dict[str, Any]
    metrics: dict[str, Any]
    baseline: dict[str, Any]
    per_fold: list[dict[str, Any]] = Field(min_length=1)
    final_model: dict[str, Any]
    predictions: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {
    "aging_mechanism_atlas": MechanismAtlas,
    "aging_senescence_scores": SenescenceScores,
    "aging_tissue_signatures": TissueSignatures,
    "aging_methylation_clock": MethylationClock,
    "age_x_training_report": TrainingReport,
    "age_x_all_donor_evaluation": AllDonorReport,
    "age_x_pseudobulk_evaluation": PseudobulkReport,
    "age_x_gene_stability_audit": GeneStabilityReport,
}
