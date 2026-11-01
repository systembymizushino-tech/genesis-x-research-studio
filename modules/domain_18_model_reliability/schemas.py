"""Data schemas for Domain 18 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from genesis_x_core.result_schema import ResultSchema


class Sweep(BaseModel):
    model_config = ConfigDict(extra="allow")
    descriptive_only: Literal[True]
    selection_permitted: Literal[False]
    settings: list[dict[str, Any]]
    note: str


class FixedCheck(BaseModel):
    model_config = ConfigDict(extra="allow")
    description: str
    status: Literal["matches_all_recorded_runs", "mismatch_with_recorded_run", "no_recorded_reference"]
    params: dict[str, Any]
    metrics: dict[str, Any]
    predictions: list[dict[str, Any]]
    n_recorded_runs_compared: int
    comparisons: list[dict[str, Any]]


class NestedCVReport(ResultSchema):
    """``nested-cv-report.json`` from ``reliability.nested_cv``. ``nested`` is null whenever the fold plan is infeasible."""
    status: Literal["nested_tuning_infeasible", "completed_nested_evaluation"]
    cell_type: str
    selection_metric: str
    effective_sample_size: dict[str, Any]
    donors: list[dict[str, Any]]
    feasibility: dict[str, Any]
    fixed_configuration_check: FixedCheck
    descriptive_sweep: Sweep
    nested: dict[str, Any] | None
    limitations: list[str]


RESULT_SCHEMAS = {"reliability_nested_cv_report": NestedCVReport}
