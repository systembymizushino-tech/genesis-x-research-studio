"""Data schemas for Domain 22 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class MethodSummary(BaseModel):
    model_config = ConfigDict(extra="allow")
    final_regret_median: float = Field(ge=0)
    final_regret_q25: float = Field(ge=0)
    final_regret_q75: float = Field(ge=0)
    median_curve: list[float]
    final_regret_per_seed: list[float]


class FunctionResult(BaseModel):
    model_config = ConfigDict(extra="allow")
    function: str
    dimensions: int = Field(ge=1)
    known_minimum: float
    methods: dict[Literal["gp_ei", "random"], MethodSummary]
    paired: dict[str, Any]


class OptimizerBenchmarkReport(ResultSchema):
    """``optimizer-benchmark.json`` from ``lab.optimizer_benchmark``."""
    status: Literal["completed_software_benchmark"]
    label: str
    budget: int = Field(ge=2)
    initial_points: int = Field(ge=2)
    repeats: int = Field(ge=1)
    results: list[FunctionResult] = Field(min_length=1)
    verdicts: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {"lab_optimizer_benchmark": OptimizerBenchmarkReport}
