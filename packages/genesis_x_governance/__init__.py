"""Security and governance gateway: principals, permissions, policies, approvals, audit."""
from genesis_x_governance.permissions import Principal, has_permission, require

__all__ = ["Principal", "has_permission", "require"]
