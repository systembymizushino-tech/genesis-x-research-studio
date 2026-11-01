"""Data schemas for Experiment Value Calculator results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema

Probability = Field(ge=0, le=1)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    rank: int = Field(ge=1)
    kind: Literal["qpcr_age_comparison", "independent_cohort_scrnaseq"]
    title: str
    claim: str
    design: str
    animals_per_group: int = Field(ge=1)
    power: float = Probability
    alpha: float = Probability
    prior: float = Probability
    prior_reason: str
    posterior_if_positive: float = Probability
    posterior_if_negative: float = Probability
    expected_bits: float = Field(ge=0, le=1)
    cost: float = Field(gt=0)
    bits_per_100_cost: float = Field(ge=0)
    effect_size_d: float | None
    planning_effect_d: float | None


class ExperimentValueReport(ResultSchema):
    """``experiment-value.json`` from ``experiments.value_ranking``."""
    status: str
    young: str
    old: str
    costs: dict[str, Any]
    candidates: list[Candidate]
    limitations: list[str]


RESULT_SCHEMAS = {"experiment_value_ranking": ExperimentValueReport}
