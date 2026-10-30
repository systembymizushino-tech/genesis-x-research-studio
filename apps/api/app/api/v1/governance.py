"""/api/v1/governance: approvals, audit trail and the permission matrix."""
from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import ApprovalDecisionBody
from genesis_x_core.storage.orm import Approval, AuditEvent
from genesis_x_governance import approvals as approvals_service
from genesis_x_governance.audit import verify_chain
from genesis_x_governance.permissions import PERMISSIONS, require
from genesis_x_workflows import engine

router = APIRouter(prefix="/governance", tags=["governance"])


@router.get("/approvals")
def list_approvals(principal: PrincipalDep, uow: UowDep, decision: str | None = "pending") -> dict:
    require(principal, "approval.read")
    stmt = select(Approval).order_by(Approval.created_at.desc()).limit(200)
    if decision:
        stmt = stmt.where(Approval.decision == decision)
    with uow() as session:
        items = [S.approval(a) for a in session.execute(stmt).scalars()]
    return {"items": items, "count": len(items)}


@router.post("/approvals/{approval_id}/decide")
def decide(approval_id: str, body: ApprovalDecisionBody, request: Request, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        approval = approvals_service.decide(session, principal, approval_id, approve=body.approve, rationale=body.rationale)
        payload = S.approval(approval)
        engine.release_approved_runs(session)
    if request.app.state.settings.inline_worker:
        engine.run_pending(request.app.state.session_factory)
    return payload


@router.get("/audit")
def audit(principal: PrincipalDep, uow: UowDep, limit: int = 100, object_id: str | None = None) -> dict:
    require(principal, "audit.read")
    stmt = select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(min(limit, 1000))
    if object_id:
        stmt = stmt.where(AuditEvent.object_id == object_id)
    with uow() as session:
        items = [S.audit_event(e) for e in session.execute(stmt).scalars()]
    return {"items": items, "count": len(items)}


@router.get("/audit/verify")
def audit_verify(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "audit.read")
    with uow() as session:
        return verify_chain(session)


@router.get("/permissions")
def permissions(principal: PrincipalDep) -> dict:
    return {"you": {"name": principal.name, "role": str(principal.role)}, "matrix": {action: sorted(str(r) for r in roles) for action, roles in PERMISSIONS.items()}}
