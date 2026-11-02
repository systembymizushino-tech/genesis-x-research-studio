"""Data schemas for Domain 25 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class ConformalRun(BaseModel):
    model_config = ConfigDict(extra="allow")
    alpha: float = Field(gt=0, lt=1)
    score: Literal["lac", "aps"]
    n: int = Field(ge=1)
    empirical_coverage: float = Field(ge=0, le=1)
    coverage_interval_95: list[float] = Field(min_length=2, max_length=2)
    items: list[dict[str, Any]]


class ConformalReport(ResultSchema):
    """``conformal-report.json`` from ``frontier.conformal_agex``."""
    status: Literal["completed_conformal_evaluation"]
    classes: list[str] = Field(min_length=2)
    n_donors: int = Field(ge=2)
    runs: list[ConformalRun] = Field(min_length=1)
    finite_threshold_alphas: list[float]
    minimum_donors_needed: dict[str, int]
    verdict: str
    limitations: list[str] = Field(min_length=1)


class HorizonReview(ResultSchema):
    """``horizon-review.json`` from ``frontier.horizon_review``."""
    status: Literal["completed_horizon_review"]
    entries: list[dict[str, Any]] = Field(min_length=1)
    flags: dict[str, str]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {"frontier_conformal_agex": ConformalReport, "frontier_horizon_review": HorizonReview}
