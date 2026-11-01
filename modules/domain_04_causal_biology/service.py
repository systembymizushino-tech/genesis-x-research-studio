"""Reading falsification reports and turning a verdict into evidence on a claim."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import ConflictError, NotFoundError
from genesis_x_provenance import resolve_uri
from genesis_x_core.storage.orm import Result
from genesis_x_governance.permissions import Principal
from modules.domain_04_causal_biology import falsification as F
from modules.domain_04_causal_biology.workflows import RESULT_TYPE


def _load(row: Result) -> dict[str, Any] | None:
    try:
        path = resolve_uri(row.payload_uri)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}


def reports(session: Session, limit: int = 20) -> list[Result]:
    return list(session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc()).limit(limit)).scalars())


def report(session: Session, result_id: str | None = None) -> dict[str, Any] | None:
    if result_id:
        row = session.get(Result, result_id)
        if row is None or row.result_type != RESULT_TYPE:
            raise NotFoundError(f"No falsification report {result_id}.")
        return _load(row)
    for row in reports(session):
        loaded = _load(row)
        if loaded:
            return loaded
    return None


def record_verdict(session: Session, principal: Principal, result_id: str, test_id: str, claim_id: str | None) -> tuple[Any, bool, str]:
    """Attach one test's verdict to a claim: survived supports it, falsified contradicts it."""
    from genesis_x_evidence.service import attach_analysis

    loaded = report(session, result_id)
    if loaded is None:
        raise NotFoundError(f"The files of falsification report {result_id} are missing.")
    test = next((t for t in loaded["tests"] if t["id"] == test_id), None)
    if test is None:
        raise NotFoundError(f"Report {result_id} has no test '{test_id}'.")
    if test["verdict"] == F.NOT_RUN:
        raise ConflictError("This test was not run, so it is not evidence either way.", code="test_not_run")
    dataset = loaded.get("dataset_ref") or {}
    context = {"organism": "Mus musculus", "cell_type": loaded.get("cell_type"), "cohort": (dataset.get("uri") or "").rsplit("/", 1)[-1].removesuffix(".h5ad") or None}
    relation = "supports" if test["verdict"] == F.SURVIVED else "contradicts"
    claim, created = attach_analysis(
        session, principal, claim_id=claim_id,
        claim={"statement": f"{test['claim'].rstrip('.')} (AGE-X, {loaded.get('cell_type')} cells, {context['cohort']}).", "claim_type": "hypothesis", "context": context,
               "method": f"Pre-registered falsification test '{test['title']}' (workflow causal.falsification_battery). {test['criterion']}",
               "alternatives": [test["null_hypothesis"]], "uncertainty": test["result"],
               "next_step": "Replicate in an independent cohort." if test_id != "independent_replication" else None},
        source={"source_type": "analysis", "citation": f"GENESIS-X causal.falsification_battery run {loaded['run_id']}, test {test_id} (pre-registration {loaded['preregistration_sha256'][:12]})",
                "independence_group": f"dataset:{dataset.get('dataset_id', 'unknown')}", "uri": f"results://{loaded['run_id']}/falsification-report.json",
                "dataset_version_id": dataset.get("dataset_version_id"), "context": context},
        relation=relation, strength="moderate" if test.get("p_value") is not None else "weak",
        limitations=" ".join([test["result"], *loaded.get("limitations", [])]),
    )
    return claim, created, relation
