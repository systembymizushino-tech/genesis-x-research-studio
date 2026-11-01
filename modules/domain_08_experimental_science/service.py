"""Reading experiment-value rankings and planning experiments from them."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import NotFoundError
from genesis_x_provenance import resolve_uri
from genesis_x_core.storage.orm import Experiment, Observation, Result
from modules.domain_08_experimental_science.workflows import RESULT_TYPE


def _load(row: Result) -> dict[str, Any] | None:
    try:
        path = resolve_uri(row.payload_uri)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}


def ranking(session: Session, result_id: str | None = None) -> dict[str, Any] | None:
    if result_id:
        row = session.get(Result, result_id)
        if row is None or row.result_type != RESULT_TYPE:
            raise NotFoundError(f"No experiment-value ranking {result_id}.")
        return _load(row)
    for row in session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc()).limit(20)).scalars():
        loaded = _load(row)
        if loaded:
            return loaded
    return None


def concluded_beliefs(session: Session) -> dict[str, dict[str, Any]]:
    """Posterior belief per candidate id from concluded experiments (newest wins): what closed-loop learning feeds back."""
    out: dict[str, dict[str, Any]] = {}
    rows = session.execute(select(Experiment).where(Experiment.status == "concluded", Experiment.kind == "experiment").order_by(Experiment.created_at)).scalars()
    for e in rows:
        cand = (e.design or {}).get("candidate_id")
        conclusion = (e.design or {}).get("conclusion")
        if cand and conclusion:
            out[cand] = {"experiment_id": e.id, "posterior": conclusion["posterior"], "outcome": conclusion["analysis"]["outcome"],
                         "p_value": conclusion["analysis"]["p_value"]}
    return out


def experiment_view(session: Session, e: Experiment, *, observations: bool = False) -> dict[str, Any]:
    out = {"id": e.id, "project_id": e.project_id, "title": e.title, "protocol_version": e.protocol_version, "design": e.design, "controls": e.controls,
           "approval_id": e.approval_id, "status": e.status, "kind": e.kind, "created_at": e.created_at.isoformat()}
    if observations:
        rows = session.execute(select(Observation).where(Observation.experiment_id == e.id).order_by(Observation.recorded_at)).scalars()
        out["observations"] = [{"id": o.id, "measurement": o.measurement, "value": o.value, "unit": o.unit, "quality_status": o.quality_status, "conditions": o.conditions,
                                "replicate": o.replicate, "recorded_by": o.recorded_by, "notes": o.notes, "recorded_at": o.recorded_at.isoformat()} for o in rows]
    return out
