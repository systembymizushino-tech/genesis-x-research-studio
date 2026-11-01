"""Data schemas for Domain 01 results."""
from __future__ import annotations

from typing import Any, Literal

from genesis_x_core.result_schema import ResultSchema


class DatasetQcReport(ResultSchema):
    """``qc-report.json`` written by ``data.dataset_qc``."""
    status: Literal["passed", "passed_with_warnings", "failed"]
    checks: dict[str, Any]
    issues: list[str]
    warnings: list[str]


RESULT_SCHEMAS = {"dataset_qc": DatasetQcReport}
