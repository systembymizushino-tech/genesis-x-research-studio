"""Policy-aware execution gateway (Domain T additional module).

Checks permissions, dataset permitted uses, consequential-operation flags and
agent scope *before* a workflow is scheduled. The result is one of
``allow``, ``requires_approval`` or ``deny`` with human-readable reasons.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from genesis_x_governance.permissions import Principal, has_permission


@dataclass
class ExecutionRequest:
    workflow_id: str
    purpose: str
    consequential: bool = False
    estimated_cost_units: float = 0.0
    dataset_permitted_uses: list[list[str]] = field(default_factory=list)
    exports_restricted_data: bool = False


@dataclass
class PolicyDecision:
    outcome: str  # allow | requires_approval | deny
    reasons: list[str]

    @property
    def allowed(self) -> bool:
        return self.outcome == "allow"


COST_APPROVAL_THRESHOLD = 100.0


def evaluate_execution(principal: Principal, request: ExecutionRequest) -> PolicyDecision:
    if not has_permission(principal, "workflow.submit"):
        return PolicyDecision("deny", [f"role '{principal.role}' may not submit workflows"])
    deny: list[str] = []
    for index, uses in enumerate(request.dataset_permitted_uses):
        if request.purpose not in uses:
            deny.append(f"input dataset #{index + 1} does not permit purpose '{request.purpose}' (permitted: {uses or 'none recorded'})")
    if deny:
        return PolicyDecision("deny", deny)

    approval: list[str] = []
    if request.consequential:
        approval.append("workflow is marked consequential (costly, irreversible or externally visible)")
    if request.estimated_cost_units > COST_APPROVAL_THRESHOLD:
        approval.append(f"estimated cost {request.estimated_cost_units} exceeds {COST_APPROVAL_THRESHOLD} units")
    if request.exports_restricted_data:
        approval.append("workflow exports restricted data")
    if principal.is_agent and request.consequential:
        approval.append("research agents may prepare but not execute consequential workflows without human authorization")
    if approval:
        return PolicyDecision("requires_approval", approval)
    return PolicyDecision("allow", ["all policy checks passed"])
