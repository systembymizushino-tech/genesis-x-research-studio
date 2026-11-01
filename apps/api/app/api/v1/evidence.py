"""/api/v1/evidence and /api/v1/knowledge-graph: claims, sources, provenance, maturity, graph."""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Header

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import ClaimCreate, EdgeCreate, LinkCreate, Promotion, SourceCreate, StatusChange
from app.services.idempotency import idempotent
from genesis_x_knowledge_graph import claim_graph as kg
from genesis_x_evidence import service
from genesis_x_governance.permissions import require

router = APIRouter(prefix="/evidence", tags=["evidence"])
graph = APIRouter(prefix="/knowledge-graph", tags=["knowledge-graph"])


def _claim_detail(session, claim) -> dict:
    assessment = service.assess_claim(session, claim, translational_review_approved=service._translational_review_approved(session, claim.id))
    return S.claim(claim) | {
        "evidence": [S.link(link) | {"source": S.source(link.source)} for link in claim.links],
        "assessment": asdict(assessment) | {"max_supported": assessment.max_supported.value},
    }


@router.get("/claims")
def list_claims(principal: PrincipalDep, uow: UowDep, min_maturity: str | None = None, status: str | None = None, limit: int = 100) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        items = [S.claim(c) for c in service.list_claims(session, min_maturity=min_maturity, status=status, limit=min(limit, 500))]
    return {"items": items, "count": len(items)}


@router.post("/claims", status_code=201)
def create_claim(body: ClaimCreate, principal: PrincipalDep, uow: UowDep, idempotency_key: str | None = Header(default=None)) -> dict:
    with uow() as session:
        return idempotent(session, principal, idempotency_key, "POST /evidence/claims", body.model_dump(mode="json"),
                          lambda: S.claim(service.create_claim(session, principal, body.model_dump(mode="json"))))


@router.get("/claims/{claim_id}")
def get_claim(claim_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        return _claim_detail(session, service.get_claim(session, claim_id))


@router.post("/sources", status_code=201)
def create_source(body: SourceCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return S.source(service.add_source(session, principal, body.model_dump(mode="json")))


@router.post("/claims/{claim_id}/links", status_code=201)
def link(claim_id: str, body: LinkCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        service.link_evidence(session, principal, claim_id, body.model_dump(mode="json"))
        return _claim_detail(session, service.get_claim(session, claim_id))


@router.post("/claims/{claim_id}/promote")
def promote(claim_id: str, body: Promotion, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        claim = service.promote(session, principal, claim_id, body.target.value, body.rationale)
        return _claim_detail(session, claim)


@router.post("/claims/{claim_id}/status")
def change_status(claim_id: str, body: StatusChange, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        claim = service.set_status(session, principal, claim_id, body.status.value, body.rationale)
        return _claim_detail(session, claim)


@graph.post("/edges", status_code=201)
def add_edge(body: EdgeCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        edge = kg.add_edge(session, principal, body.model_dump())
        return {"id": edge.id, "status": kg.current_status(session, edge)}


@graph.get("/neighbors")
def neighbors(node_type: str, node_id: str, principal: PrincipalDep, uow: UowDep, min_maturity: str | None = None) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        items = kg.neighbors(session, node_type, node_id, min_maturity=min_maturity)
    return {"node": {"type": node_type, "id": node_id}, "edges": items, "count": len(items)}
