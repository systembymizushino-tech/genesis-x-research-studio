"""Example: an approval with separation of duties, an agent's limits, and the tamper-evident audit chain.

    python modules/domain_20_governance/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_core.contracts import Role
    from genesis_x_core.errors import PermissionDeniedError
    from genesis_x_core.storage.db import session_scope
    from genesis_x_governance.approvals import decide, request_approval
    from genesis_x_governance.audit import verify_chain
    from genesis_x_governance.permissions import Principal, has_permission
    from genesis_x_workflows.sandbox import Sandbox

    carol, bob, agent = Principal("carol", Role.ADMIN), Principal("bob", Role.REVIEWER), Principal("assistant", Role.AGENT)
    with Sandbox() as box, session_scope(box.factory) as session:
        approval = request_approval(session, carol, action="model.promote", subject_type="model_version", subject_id="mv_example", reasons=["example"])
        try:
            decide(session, carol, approval.id, approve=True, rationale="I would like to approve my own request.")
        except PermissionDeniedError as exc:
            print(f"Carol, an admin, approving her own request: refused ({exc})")
        decided = decide(session, bob, approval.id, approve=True, rationale="Reviewed the evaluation record and its baseline.")
        print(f"Bob, a reviewer: {decided.decision}")
        print(f"Can an agent approve? {has_permission(agent, 'approval.decide')}. Can it promote evidence? {has_permission(agent, 'evidence.promote')}")
        chain = verify_chain(session)
        print(f"Audit chain: {chain['events_checked']} events, valid: {chain['valid']}")
    return chain


if __name__ == "__main__":
    main()
