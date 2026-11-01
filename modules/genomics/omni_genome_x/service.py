"""Locating the current reference index and AGE-X gene results for the API and workflows."""
from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.provenance import resolve_uri
from genesis_x_core.storage.orm import Result, WorkflowRun
from modules.genomics.omni_genome_x.index import ReferenceIndex

INDEX_RESULT = "genomics_reference_index"
ENRICHMENT_RESULT = "genomics_enrichment"
STABILITY_WORKFLOW = "aging.gene_stability_audit"

_cache: dict[tuple[str, float], ReferenceIndex] = {}
_lock = threading.Lock()


def latest_index_result(session: Session) -> Result | None:
    return session.execute(select(Result).where(Result.result_type == INDEX_RESULT).order_by(Result.created_at.desc())).scalars().first()


def open_index(session: Session) -> tuple[ReferenceIndex, Result] | None:
    """The newest built index, or None if none has been built (or its file is gone)."""
    result = latest_index_result(session)
    if result is None:
        return None
    try:
        path = resolve_uri(result.payload_uri)
    except ValueError:
        return None
    if not path.is_file():
        return None
    key = (str(path), path.stat().st_mtime)
    with _lock:
        index = _cache.get(key)
        if index is None:
            for old_key, old in list(_cache.items()):
                if old_key[0] == key[0]:
                    old.close()
                    del _cache[old_key]
            index = _cache[key] = ReferenceIndex(path)
    return index, result


def latest_stability_run(session: Session, run_id: str | None = None) -> WorkflowRun | None:
    stmt = select(WorkflowRun).where(WorkflowRun.workflow_id == STABILITY_WORKFLOW, WorkflowRun.state == "succeeded")
    if run_id:
        stmt = stmt.where(WorkflowRun.id == run_id)
    return session.execute(stmt.order_by(WorkflowRun.created_at.desc())).scalars().first()


def stability_genes(session: Session, run_id: str | None = None, min_folds: int | None = None) -> dict[str, Any] | None:
    """Genes selected in at least ``min_folds`` folds (default: every fold) of a gene-stability run."""
    run = latest_stability_run(session, run_id)
    if run is None:
        return None
    report_row = session.execute(select(Result).where(Result.run_id == run.id, Result.result_type == "age_x_gene_stability_audit")).scalars().first()
    if report_row is None:
        return None
    try:
        report_path = resolve_uri(report_row.payload_uri)
    except ValueError:
        return None
    table = report_path.with_name("gene-stability.csv")
    if not report_path.is_file() or not table.is_file():
        return None
    report = json.loads(report_path.read_text(encoding="utf-8"))
    n_folds = int(report.get("n_folds") or 0)
    need = min_folds or n_folds
    with table.open(encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if int(r["selected_folds"]) >= need]
    return {
        "run_id": run.id,
        "n_folds": n_folds,
        "min_folds": need,
        "cell_type": report.get("cell_type"),
        "dataset_ref": report.get("dataset_ref"),
        "genes": [{"symbol": r["gene"], "selected_folds": int(r["selected_folds"]), "mean_selection_rank": float(r["mean_selection_rank"])} for r in rows],
    }


def latest_enrichment(session: Session, source_run_id: str | None = None) -> dict[str, Any] | None:
    rows = session.execute(select(Result).where(Result.result_type == ENRICHMENT_RESULT).order_by(Result.created_at.desc())).scalars().all()
    for row in rows:
        if source_run_id and (row.lineage or {}).get("source_run_id") != source_run_id:
            continue
        try:
            path = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id}
    return None


def index_file(result: Result) -> Path:
    return resolve_uri(result.payload_uri)
