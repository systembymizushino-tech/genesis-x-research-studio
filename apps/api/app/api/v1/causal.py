"""/api/v1/causal: Scientific Falsification Engine (Domain D)."""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter
from pydantic import Field

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import Body
from genesis_x_governance.permissions import require
from modules.domain_04_causal_biology import LIMITATIONS
from modules.domain_04_causal_biology import falsification as F
from modules.domain_04_causal_biology import service

router = APIRouter(prefix="/causal", tags=["causal"])


@router.get("/tests")
def tests(principal: PrincipalDep) -> dict:
    """The falsification tests the engine can pre-register, with their decision rules."""
    require(principal, "workflow.read")
    return {"items": [asdict(spec) for spec in F.CATALOGUE.values()], "limitations": LIMITATIONS}


@router.get("/falsification")
def latest(principal: PrincipalDep, uow: UowDep, result_id: str | None = None) -> dict:
    """The newest falsification report (or one by result id), with every verdict and null distribution."""
    require(principal, "workflow.read")
    with uow() as session:
        loaded = service.report(session, result_id)
    if loaded is None:
        return {"available": False, "message": "No falsification report yet. Run: genesis-x run causal.falsification_battery --dataset tms_liver_smartseq2"}
    return {"available": True, **loaded}


@router.get("/falsification/history")
def history(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "workflow.read")
    with uow() as session:
        rows = service.reports(session)
        items = [{"result_id": r.id, "run_id": r.run_id, "created_at": r.created_at.isoformat(), **(r.summary or {})} for r in rows]
    return {"items": items}


class VerdictEvidence(Body):
    claim_id: str | None = Field(default=None, description="Existing claim to attach the verdict to; omit to create (or reuse) a claim stating the tested finding.")


@router.post("/falsification/{result_id}/tests/{test_id}/evidence", status_code=201)
def record_verdict(result_id: str, test_id: str, body: VerdictEvidence, principal: PrincipalDep, uow: UowDep) -> dict:
    """Attach a verdict to a claim as evidence: a survived test supports it, a falsified one contradicts it."""
    with uow() as session:
        claim, created, relation = service.record_verdict(session, principal, result_id, test_id, body.claim_id)
        return {"claim": S.claim(claim), "relation": relation, "linked": created}
