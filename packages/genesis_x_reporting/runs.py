"""Run reports: the run, its results and its reproducibility passport, with every output file re-hashed."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.storage.orm import Result, WorkflowRun
from genesis_x_validation.reproducibility import ReproducibilityPassport, verify_outputs
from genesis_x_workflows.definitions import results_root


def run_report(session: Session, run_id: str, *, serialize_run: Any, serialize_result: Any) -> dict[str, Any]:
    """``serialize_run`` and ``serialize_result`` turn ORM rows into the caller's public shape (the API passes its serializers)."""
    from genesis_x_workflows import engine

    run: WorkflowRun = engine.get_run(session, run_id)
    results = [serialize_result(r) for r in session.execute(select(Result).where(Result.run_id == run_id)).scalars()]
    passport_path = results_root() / run_id / "reproducibility-passport.json"
    passport, verification = None, None
    if passport_path.is_file():
        model = ReproducibilityPassport.model_validate(json.loads(passport_path.read_text(encoding="utf-8")))
        passport = model.model_dump(mode="json")
        verification = verify_outputs(model)
    return {"run": serialize_run(run), "results": results, "passport": passport, "output_verification": verification}
