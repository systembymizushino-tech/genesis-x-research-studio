"""Human approval boundaries (blueprint section 14).

Separation of duties: the person who requested an action can never approve
it, and agents can never approve anything.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from genesis_x_core.contracts import ApprovalDecision
from genesis_x_core.errors import ConflictError, NotFoundError, PermissionDeniedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import utcnow
from genesis_x_core.storage.orm import Approval
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require


def request_approval(
    session: Session,
    principal: Principal,
    *,
    action: str,
    subject_type: str,
    subject_id: str,
    reasons: list[str],
    scope: dict | None = None,
    expires_at: datetime | None = None,
) -> Approval:
    approval = Approval(
        id=new_id("approval"),
        action=action,
        subject_type=subject_type,
        subject_id=subject_id,
        scope=scope or {},
        reasons=reasons,
        requested_by=principal.name,
        decision=ApprovalDecision.PENDING,
        expires_at=expires_at,
    )
    session.add(approval)
    session.flush()
    record_event(session, principal, "approval.request", "approval", approval.id, details={"action": action, "subject_id": subject_id})
    return approval


def decide(session: Session, principal: Principal, approval_id: str, *, approve: bool, rationale: str) -> Approval:
    require(principal, "approval.decide")
    approval = session.get(Approval, approval_id)
    if approval is None:
        raise NotFoundError(f"Approval {approval_id} not found.")
    if approval.decision != ApprovalDecision.PENDING:
        raise ConflictError(f"Approval {approval_id} was already decided ({approval.decision}).")
    if approval.requested_by == principal.name:
        raise PermissionDeniedError("Separation of duties: the requester cannot approve their own request.")
    if not rationale or len(rationale.strip()) < 10:
        raise PermissionDeniedError("A decision needs a written rationale of at least 10 characters.")
    approval.decision = ApprovalDecision.APPROVED if approve else ApprovalDecision.REJECTED
    approval.approver = principal.name
    approval.rationale = rationale.strip()
    approval.decided_at = utcnow()
    session.flush()
    record_event(session, principal, "approval.decide", "approval", approval.id, details={"decision": str(approval.decision)})
    return approval


def is_approved(approval: Approval | None) -> bool:
    if approval is None or approval.decision != ApprovalDecision.APPROVED:
        return False
    if approval.expires_at is not None:
        expires = approval.expires_at
        now = utcnow() if expires.tzinfo else utcnow().replace(tzinfo=None)
        if expires < now:
            return False
    return True
