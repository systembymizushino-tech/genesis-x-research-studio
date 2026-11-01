"""Data schemas for reproducibility-audit results."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from genesis_x_core.result_schema import ResultSchema


class AuditItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["dataset_version", "model_artifact", "passport"]
    id: str
    uri: str
    status: Literal["verified", "changed", "unreachable_or_unrecorded", "no_passport"]
    detail: str


class IntegrityAudit(ResultSchema):
    """``integrity-audit.json`` from ``integrity.reproducibility_audit``."""
    status: str
    verdict: Literal["intact", "integrity_problem"]
    audit_chain: dict[str, Any]
    counts: dict[str, dict[str, int]]
    changed: list[AuditItem]
    items: list[AuditItem]
    limitations: list[str]


RESULT_SCHEMAS = {"integrity_audit": IntegrityAudit}
