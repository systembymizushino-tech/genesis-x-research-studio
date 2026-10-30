import pytest
from sqlalchemy import update

from genesis_x_core.errors import PermissionDeniedError
from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import AuditEvent
from genesis_x_governance.approvals import decide, is_approved, request_approval
from genesis_x_governance.audit import record_event, verify_chain
from genesis_x_governance.permissions import PERMISSIONS, has_permission
from genesis_x_governance.policies import ExecutionRequest, evaluate_execution
from tests.conftest import ALICE, BOB, CAROL, DAVE


def test_permission_matrix_denies_unknown_actions_and_scopes_agents():
    assert not has_permission(CAROL, "something.unlisted")
    assert has_permission(DAVE, "workflow.submit")
    for action in ("approval.decide", "model.approve", "evidence.promote", "audit.read", "workflow.cancel"):
        assert not has_permission(DAVE, action), action
    assert all(roles for roles in PERMISSIONS.values())


def test_audit_chain_detects_tampering(factory):
    with session_scope(factory) as s:
        for i in range(3):
            record_event(s, ALICE, "test.op", "thing", f"obj{i}", details={"api_key": "secret", "n": i})
    with session_scope(factory) as s:
        assert verify_chain(s) == {"valid": True, "events_checked": 3, "first_invalid_seq": None}
        event = s.query(AuditEvent).filter_by(seq=1).one()
        assert event.details["api_key"] == "[redacted]"
        s.execute(update(AuditEvent).where(AuditEvent.seq == 2).values(outcome="edited"))
    with session_scope(factory) as s:
        result = verify_chain(s)
        assert result["valid"] is False and result["first_invalid_seq"] == 2


def test_separation_of_duties_on_approvals(factory):
    with session_scope(factory) as s:
        approval = request_approval(s, BOB, action="x", subject_type="workflow_run", subject_id="run_1", reasons=["costly"])
        with pytest.raises(PermissionDeniedError, match="Separation of duties"):
            decide(s, BOB, approval.id, approve=True, rationale="looks fine to me")
        with pytest.raises(PermissionDeniedError):
            decide(s, ALICE, approval.id, approve=True, rationale="researchers cannot approve")
        with pytest.raises(PermissionDeniedError):
            decide(s, DAVE, approval.id, approve=True, rationale="agents cannot approve")
        decided = decide(s, CAROL, approval.id, approve=True, rationale="Budget and data use checked.")
        assert is_approved(decided)


def test_execution_policy_outcomes():
    ok = evaluate_execution(ALICE, ExecutionRequest("w", "research", dataset_permitted_uses=[["research"]]))
    assert ok.outcome == "allow"
    denied = evaluate_execution(ALICE, ExecutionRequest("w", "commercial", dataset_permitted_uses=[["research"]]))
    assert denied.outcome == "deny" and "does not permit" in denied.reasons[0]
    costly = evaluate_execution(ALICE, ExecutionRequest("w", "research", estimated_cost_units=500))
    assert costly.outcome == "requires_approval"
    agent = evaluate_execution(DAVE, ExecutionRequest("w", "research", consequential=True))
    assert agent.outcome == "requires_approval" and any("agents" in r for r in agent.reasons)
