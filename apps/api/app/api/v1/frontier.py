"""/api/v1/frontier: Domain 25, the horizon register and conformal prediction for AGE-X."""
from __future__ import annotations

import json

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from genesis_x_core.errors import NotFoundError
from genesis_x_core.storage.orm import Result
from genesis_x_governance.permissions import require
from genesis_x_validation.conformal import min_calibration_size
from modules.domain_25_frontier_research.horizon import gather, load_register, review
from modules.domain_25_frontier_research.workflows import CONFORMAL_RESULT

router = APIRouter(prefix="/frontier", tags=["frontier"])


@router.get("/horizon")
def horizon(principal: PrincipalDep, uow: UowDep) -> dict:
    """Every horizon entry with its advance and kill criteria evaluated against the records now. Stores nothing."""
    require(principal, "evidence.read")
    with uow() as session:
        facts = gather(session)
    return review(load_register(), facts)


@router.get("/horizon/{entry_id}")
def horizon_entry(entry_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "evidence.read")
    out = horizon(principal, uow)
    found = next((e for e in out["entries"] if e["id"] == entry_id), None)
    if found is None:
        raise NotFoundError(f"No horizon entry '{entry_id}'.")
    return found


@router.get("/conformal")
def conformal(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest AGE-X conformal evaluation (workflow frontier.conformal_agex)."""
    from genesis_x_provenance import resolve_uri

    require(principal, "workflow.read")
    with uow() as session:
        for row in session.execute(select(Result).where(Result.result_type == CONFORMAL_RESULT).order_by(Result.created_at.desc()).limit(10)).scalars():
            try:
                path = resolve_uri(row.payload_uri)
            except ValueError:
                continue
            if path.is_file():
                return {"available": True, "result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat(), **json.loads(path.read_text(encoding="utf-8"))}
    return {"available": False, "message": "No conformal evaluation yet. Run: genesis-x run frontier.conformal_agex --dataset tms_liver_smartseq2"}


@router.get("/conformal/calibration-size")
def calibration_size(principal: PrincipalDep, alpha: float = Query(gt=0, lt=1)) -> dict:
    """How many calibration items split conformal needs before its threshold is finite at this error rate."""
    require(principal, "system.read")
    n = min_calibration_size(alpha)
    return {"alpha": alpha, "minimum_calibration_items": n, "minimum_items_with_one_held_out": n + 1,
            "rule": "The threshold is the ceil((n + 1)(1 - alpha))-th smallest calibration score, which exists only when that rank is at most n."}
