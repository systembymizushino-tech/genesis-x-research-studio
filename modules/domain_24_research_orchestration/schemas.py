"""Data schemas for Domain 24 results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class Lane(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: Literal["decisions", "integrity", "experiments", "evidence_gaps", "data"]
    title: str
    items: list[dict[str, Any]]


class PortfolioReview(ResultSchema):
    """``portfolio-review.json`` from ``portfolio.review``."""
    status: Literal["completed_portfolio_review"]
    lanes: list[Lane] = Field(min_length=1)
    next: list[dict[str, Any]]
    headline: dict[str, Any] | None
    policy: dict[str, Any]
    programmes: list[dict[str, Any]]
    claims: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {"portfolio_review": PortfolioReview}
