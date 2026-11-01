"""Reading the latest quantum report."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_provenance import resolve_uri
from genesis_x_core.storage.orm import Result
from modules.domain_09_quantum_research.workflows import RESULT_TYPE


def latest_report(session: Session) -> dict[str, Any] | None:
    for row in session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc())).scalars():
        try:
            path = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}
    return None
