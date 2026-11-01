"""Read-only views of Domain 18 results for the API and the dashboard."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from genesis_x_core.storage.orm import Result
from modules.domain_18_model_reliability.workflows import RESULT_TYPE


def latest_nested_cv(session, result_id: str | None = None) -> dict[str, Any] | None:
    """The newest ``reliability.nested_cv`` report (or one by result id) whose file is still on disk.

    The report is returned as recorded; nothing is recomputed or rewritten.
    """
    from genesis_x_provenance import resolve_uri

    query = select(Result).where(Result.result_type == RESULT_TYPE)
    query = query.where(Result.id == result_id) if result_id else query.order_by(Result.created_at.desc()).limit(10)
    for row in session.execute(query).scalars():
        try:
            path = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}
    return None
