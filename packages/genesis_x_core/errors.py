"""Structured platform errors.

Every error has a stable machine-readable ``code`` and an HTTP status the API
layer maps it to. Messages must never contain secrets or credentials.
"""
from __future__ import annotations

from typing import Any


class GenesisError(Exception):
    code = "genesis_error"
    http_status = 400

    def __init__(self, message: str, *, code: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


class NotFoundError(GenesisError):
    code = "not_found"
    http_status = 404


class ConflictError(GenesisError):
    code = "conflict"
    http_status = 409


class AuthenticationError(GenesisError):
    code = "authentication_required"
    http_status = 401


class PermissionDeniedError(GenesisError):
    code = "permission_denied"
    http_status = 403


class ValidationFailedError(GenesisError):
    code = "validation_failed"
    http_status = 422


class ReadinessError(ValidationFailedError):
    """Data or evidence is insufficient for a defensible analysis or prediction."""

    code = "readiness_blocked"


class ApprovalRequiredError(GenesisError):
    code = "approval_required"
    http_status = 409


class ModuleNotImplementedError(GenesisError):
    code = "module_not_implemented"
    http_status = 501
