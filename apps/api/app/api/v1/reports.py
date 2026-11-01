"""/api/v1/reports and /api/v1/benchmarks: reproducibility records and benchmark definitions."""
from __future__ import annotations

from fastapi import APIRouter

import genesis_x_reporting as reporting
from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from genesis_x_governance.permissions import require
from modules.domain_18_model_reliability.benchmarks import load_benchmarks

router = APIRouter(prefix="/reports", tags=["reports"])
benchmarks = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.get("/runs/{run_id}")
def run_report(run_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    """Run, results, and its reproducibility passport with output re-verification."""
    require(principal, "workflow.read")
    with uow() as session:
        return reporting.run_report(session, run_id, serialize_run=S.run, serialize_result=S.result)


@router.get("/integrity")
def integrity(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest reproducibility audit: what was re-checked and anything that changed since it was recorded."""
    from modules.domain_19_scientific_integrity.audit import latest_audit

    require(principal, "workflow.read")
    with uow() as session:
        loaded = latest_audit(session)
    if loaded is None:
        return {"available": False, "message": "No audit yet. Run: genesis-x run integrity.reproducibility_audit"}
    return {"available": True, **loaded}


@benchmarks.get("")
def list_benchmarks(principal: PrincipalDep) -> dict:
    require(principal, "system.read")
    items = load_benchmarks()
    return {"items": items, "count": len(items)}


@benchmarks.get("/nested-cv")
def nested_cv(principal: PrincipalDep, uow: UowDep, result_id: str | None = None) -> dict:
    """The newest nested cross-validation report (or one by result id): fold plan, feasibility, fixed-setting check and descriptive sweep."""
    from modules.domain_18_model_reliability.service import latest_nested_cv

    require(principal, "workflow.read")
    with uow() as session:
        loaded = latest_nested_cv(session, result_id)
    if loaded is None:
        return {"available": False, "message": "No nested cross-validation report yet. Run: genesis-x run reliability.nested_cv --dataset tms_liver_smartseq2"}
    return {"available": True, **loaded}
