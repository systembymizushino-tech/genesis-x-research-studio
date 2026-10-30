"""API-key authentication. Keys are compared by SHA-256 hash in constant time."""
from __future__ import annotations

import hmac
import logging
import secrets

from fastapi import Request

from app.core.config import Settings, hash_key
from genesis_x_core.contracts import Role
from genesis_x_core.errors import AuthenticationError
from genesis_x_governance.permissions import Principal

log = logging.getLogger("genesis_x.security")
DEV_PRINCIPAL = Principal("dev-admin", Role.ADMIN)


def _presented_key(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return request.headers.get("x-api-key") or None


def authenticate(request: Request, settings: Settings) -> Principal:
    key = _presented_key(request)
    if key:
        digest = hash_key(key)
        for stored, (name, role) in settings.api_keys.items():
            if hmac.compare_digest(stored, digest):
                return Principal(name, role)
        raise AuthenticationError("Invalid API key.")
    if settings.auth_mode == "dev":
        return DEV_PRINCIPAL
    raise AuthenticationError("Missing API key. Send 'Authorization: Bearer <key>' or 'X-API-Key'.")


def generate_key() -> str:
    return "gx_" + secrets.token_urlsafe(32)
