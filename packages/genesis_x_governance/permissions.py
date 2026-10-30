"""Role-based access control.

The permission table is deliberately explicit: an action missing from it is
denied to everyone. Agents (AI research agents) are a separate role so their
authority can be scoped independently of human researchers.
"""
from __future__ import annotations

from dataclasses import dataclass

from genesis_x_core.contracts import Role
from genesis_x_core.errors import PermissionDeniedError

R, V, A, S, G = Role.RESEARCHER, Role.REVIEWER, Role.ADMIN, Role.SERVICE, Role.AGENT
ALL = frozenset({R, V, A, S, G})
HUMANS = frozenset({R, V, A})

PERMISSIONS: dict[str, frozenset[Role]] = {
    "system.read": ALL,
    "module.read": ALL,
    "dataset.read": ALL,
    "dataset.register": frozenset({R, A, S}),
    "dataset.qc": frozenset({R, A, S}),
    "model.read": ALL,
    "model.register": frozenset({R, A, S}),
    "model.evaluate": frozenset({R, A, S}),
    "model.review": frozenset({V, A}),
    "model.approve": frozenset({V, A}),
    "model.retire": frozenset({V, A}),
    "predict.run": frozenset({R, V, A, S, G}),
    "evidence.read": ALL,
    "evidence.create": frozenset({R, V, A, S, G}),
    "evidence.promote": frozenset({R, V, A}),
    "evidence.promote_high": frozenset({V, A}),
    "graph.write": frozenset({R, V, A, S, G}),
    "workflow.read": ALL,
    "workflow.submit": frozenset({R, V, A, S, G}),
    "workflow.cancel": frozenset({R, V, A}),
    "experiment.read": ALL,
    "experiment.create": frozenset({R, A}),
    "approval.read": ALL,
    "approval.decide": frozenset({V, A}),
    "audit.read": frozenset({V, A}),
    "admin.manage": frozenset({A}),
}


@dataclass(frozen=True)
class Principal:
    name: str
    role: Role

    @property
    def is_agent(self) -> bool:
        return self.role == Role.AGENT

    @property
    def is_human(self) -> bool:
        return self.role in HUMANS


def has_permission(principal: Principal, action: str) -> bool:
    return principal.role in PERMISSIONS.get(action, frozenset())


def require(principal: Principal, action: str) -> None:
    if not has_permission(principal, action):
        raise PermissionDeniedError(
            f"Role '{principal.role}' may not perform '{action}'.",
            details={"action": action, "role": str(principal.role)},
        )
