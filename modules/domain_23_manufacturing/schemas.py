"""Data schemas for Domain 23 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class Criterion(BaseModel):
    model_config = ConfigDict(extra="allow")
    level: int = Field(ge=0, le=9)
    id: str
    status: Literal["met", "not_met", "contradicted", "no_source"]
    summary: str
    evidence: list[dict[str, Any]]


class CandidateReadiness(BaseModel):
    model_config = ConfigDict(extra="allow")
    symbol: str
    level: int = Field(ge=0, le=9)
    blocker: str | None
    criteria: list[Criterion] = Field(min_length=10, max_length=10)


class ReadinessReport(ResultSchema):
    """``readiness-report.json`` from ``readiness.assess``."""
    status: Literal["completed_readiness_assessment"]
    ladder: list[dict[str, Any]] = Field(min_length=10, max_length=10)
    candidates: list[CandidateReadiness]
    n_candidates: int = Field(ge=0)
    levels: dict[str, int]
    levers: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)
    sources: list[dict[str, Any]]


RESULT_SCHEMAS = {"candidate_readiness_report": ReadinessReport}
