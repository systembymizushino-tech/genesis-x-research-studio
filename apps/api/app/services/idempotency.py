"""Idempotency keys for POST operations that may be retried by clients."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from genesis_x_core.errors import ConflictError
from genesis_x_core.provenance import canonical_json, sha256_bytes
from genesis_x_core.storage.orm import IdempotencyKey
from genesis_x_governance.permissions import Principal


def idempotent(session: Session, principal: Principal, key: str | None, endpoint: str, body: Any, compute: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    if not key:
        return compute()
    request_hash = sha256_bytes(canonical_json(body).encode())
    stored = session.get(IdempotencyKey, (key, principal.name))
    if stored is not None:
        if stored.endpoint != endpoint or stored.request_hash != request_hash:
            raise ConflictError("Idempotency-Key was already used with a different request.", code="idempotency_key_reused")
        return stored.response
    response = compute()
    session.add(IdempotencyKey(key=key, principal=principal.name, endpoint=endpoint, request_hash=request_hash, response=response, status_code=200))
    session.flush()
    return response
