"""Submitting workflow jobs from the API (long-running work returns a run id, never blocks)."""
from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.schemas import serializers as S
from genesis_x_core.storage.orm import Dataset, DatasetVersion
from genesis_x_governance.permissions import Principal
from genesis_x_workflows.engine import get_run, run_pending, submit


def permitted_uses_for_inputs(session: Session, inputs: dict[str, Any]) -> list[list[str]]:
    uses = []
    for key, value in inputs.items():
        if key.endswith("dataset_version_id") and isinstance(value, str):
            version = session.get(DatasetVersion, value)
            if version is not None:
                dataset = session.get(Dataset, version.dataset_id)
                uses.append(list(dataset.permitted_uses or []))
    return uses


def submit_job(request: Request, principal: Principal, workflow_id: str, *, inputs: dict[str, Any], parameters: dict[str, Any] | None = None,
               idempotency_key: str | None = None, project_id: str | None = None) -> dict[str, Any]:
    factory = request.app.state.session_factory
    from genesis_x_core.storage.db import session_scope

    with session_scope(factory) as session:
        run = submit(session, principal, workflow_id, inputs=inputs, parameters=parameters, idempotency_key=idempotency_key,
                     dataset_permitted_uses=permitted_uses_for_inputs(session, inputs), project_id=project_id)
        run_id = run.id
    if request.app.state.settings.inline_worker:
        run_pending(factory)
    with session_scope(factory) as session:
        return S.run(get_run(session, run_id))
