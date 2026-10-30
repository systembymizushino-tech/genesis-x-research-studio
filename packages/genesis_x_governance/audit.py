"""Tamper-evident audit trail.

Each event stores ``hash = sha256(prev_hash + canonical_json(content))``. Editing
or deleting any row breaks every later hash, which ``verify_chain`` detects.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import canonical_json, sha256_bytes, utcnow
from genesis_x_core.storage.orm import AuditEvent
from genesis_x_governance.permissions import Principal

GENESIS_HASH = "0" * 64
_REDACT = ("key", "secret", "token", "password", "credential")


def _redact(details: dict[str, Any]) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for k, v in details.items():
        if any(word in k.lower() for word in _REDACT):
            clean[k] = "[redacted]"
        elif isinstance(v, dict):
            clean[k] = _redact(v)
        else:
            clean[k] = v
    return clean


def _content(event: AuditEvent) -> dict[str, Any]:
    return {
        "seq": event.seq,
        "actor": event.actor,
        "actor_role": event.actor_role,
        "operation": event.operation,
        "object_type": event.object_type,
        "object_id": event.object_id,
        "outcome": event.outcome,
        "details": event.details,
        "created_at": event.created_at.isoformat(),
    }


def record_event(
    session: Session,
    principal: Principal,
    operation: str,
    object_type: str,
    object_id: str | None,
    *,
    outcome: str = "success",
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    last = session.execute(select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(1)).scalar_one_or_none()
    event = AuditEvent(
        id=new_id("audit_event"),
        seq=(last.seq + 1) if last else 1,
        actor=principal.name,
        actor_role=str(principal.role),
        operation=operation,
        object_type=object_type,
        object_id=object_id,
        outcome=outcome,
        details=_redact(details or {}),
        prev_hash=last.hash if last else GENESIS_HASH,
        hash="",
        created_at=utcnow().replace(microsecond=0),
    )
    event.hash = sha256_bytes((event.prev_hash + canonical_json(_content(event))).encode())
    session.add(event)
    session.flush()
    return event


def verify_chain(session: Session) -> dict[str, Any]:
    events = session.execute(select(AuditEvent).order_by(AuditEvent.seq)).scalars().all()
    prev = GENESIS_HASH
    for expected_seq, event in enumerate(events, start=1):
        created = event.created_at
        if created.tzinfo is None:  # SQLite drops tzinfo; timestamps are stored as UTC
            from datetime import UTC

            event_created = created.replace(tzinfo=UTC)
        else:
            event_created = created
        content = _content(event) | {"created_at": event_created.isoformat()}
        recomputed = sha256_bytes((prev + canonical_json(content)).encode())
        if event.seq != expected_seq or event.prev_hash != prev or event.hash != recomputed:
            return {"valid": False, "events_checked": expected_seq, "first_invalid_seq": event.seq}
        prev = event.hash
    return {"valid": True, "events_checked": len(events), "first_invalid_seq": None}


def count_events(session: Session) -> int:
    return session.execute(select(func.count()).select_from(AuditEvent)).scalar_one()
