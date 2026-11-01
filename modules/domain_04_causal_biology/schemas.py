"""Data schemas for Scientific Falsification Engine results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class TestRecord(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    title: str
    claim: str
    null_hypothesis: str
    prediction: str
    criterion: str
    statistic: str
    verdict: Literal["survived", "falsified", "not_run"]
    p_value: float | None = Field(default=None, ge=0, le=1)
    result: str
    null: dict[str, Any] | None = None


class FalsificationReport(ResultSchema):
    """``falsification-report.json`` from ``causal.falsification_battery``."""
    status: str
    preregistration_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    n_donors: int
    observed_accuracy: float | None
    every_fold_genes: list[str]
    counts: dict[Literal["survived", "falsified", "not_run"], int]
    tests: list[TestRecord]
    limitations: list[str]


RESULT_SCHEMAS = {"falsification_report": FalsificationReport}
