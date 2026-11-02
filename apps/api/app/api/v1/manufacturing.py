"""/api/v1/manufacturing: Domain 23, the Candidate-to-Development Readiness Model."""
from __future__ import annotations

import json

from fastapi import APIRouter
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from genesis_x_core.errors import NotFoundError
from genesis_x_core.storage.orm import Result
from genesis_x_governance.permissions import require
from modules.domain_23_manufacturing.config import defaults
from modules.domain_23_manufacturing.readiness import LADDER, assess, gather
from modules.domain_23_manufacturing.workflows import RESULT_TYPE, WORKFLOW_ID

router = APIRouter(prefix="/manufacturing", tags=["manufacturing"])


def _live(session) -> dict:
    candidates, shared, sources = gather(session)
    shared["power_threshold"] = float(defaults(WORKFLOW_ID)["powered_experiment_threshold"])
    return {**assess(candidates, shared), "sources": sources}


def _stored(session) -> dict | None:
    from genesis_x_provenance import resolve_uri

    for row in session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc()).limit(10)).scalars():
        try:
            path = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}
    return None


@router.get("/readiness/ladder")
def ladder(principal: PrincipalDep) -> dict:
    """The readiness rungs, what each asks and which domain supplies its evidence."""
    require(principal, "evidence.read")
    return {"items": [{"level": r.level, "id": r.id, "title": r.title, "question": r.question, "source": r.source} for r in LADDER]}


@router.get("/readiness")
def readiness(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest stored readiness snapshot (workflow readiness.assess)."""
    require(principal, "evidence.read")
    with uow() as session:
        stored = _stored(session)
    if stored is None:
        return {"available": False, "message": "No readiness snapshot yet. Run: genesis-x run readiness.assess (GET /readiness/live shows the current state)."}
    return {"available": True, "stored": True, **stored}


@router.get("/readiness/live")
def readiness_live(principal: PrincipalDep, uow: UowDep) -> dict:
    """Every candidate scored from the platform's records now. Computes; stores nothing."""
    require(principal, "evidence.read")
    with uow() as session:
        live = _live(session)
        stored = _stored(session)
    snapshot = None
    if stored:
        before = {c["symbol"]: c["level"] for c in stored["candidates"]}
        changed = [{"symbol": c["symbol"], "before": before.get(c["symbol"]), "now": c["level"]} for c in live["candidates"] if before.get(c["symbol"]) != c["level"]]
        snapshot = {"result_id": stored["result_id"], "run_id": stored["run_id"], "created_at": stored["created_at"], "changed": changed}
    return {"available": bool(live["candidates"]), "stored": False, **live, "snapshot": snapshot,
            **({} if live["candidates"] else {"message": "No candidates yet: run aging.gene_stability_audit and experiments.value_ranking."})}


@router.get("/readiness/candidates/{symbol}")
def candidate(symbol: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        live = _live(session)
    found = next((c for c in live["candidates"] if c["symbol"].upper() == symbol.upper()), None)
    if found is None:
        raise NotFoundError(f"'{symbol}' is not a readiness candidate.")
    return found | {"ladder": live["ladder"], "limitations": live["limitations"]}
