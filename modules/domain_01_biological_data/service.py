"""Read the newest Domain 01 results for the API and dashboard (nothing is computed here)."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.storage.orm import Result, WorkflowRun


def _load(row: Result) -> dict[str, Any] | None:
    from genesis_x_provenance import resolve_uri

    try:
        path = resolve_uri(row.payload_uri)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat(), **json.loads(path.read_text(encoding="utf-8"))}


def latest(session: Session, result_type: str, *, dataset_version_id: str | None = None, limit: int = 50) -> dict[str, Any] | None:
    rows = session.execute(select(Result).where(Result.result_type == result_type).order_by(Result.created_at.desc()).limit(limit)).scalars()
    for row in rows:
        if dataset_version_id and (row.lineage or {}).get("dataset", {}).get("dataset_version_id") != dataset_version_id:
            continue
        loaded = _load(row)
        if loaded:
            return loaded
    return None


def audits(session: Session) -> list[dict[str, Any]]:
    """The newest audit of each dataset version, summaries only."""
    seen: dict[str, dict[str, Any]] = {}
    for row in session.execute(select(Result).where(Result.result_type == "single_cell_audit").order_by(Result.created_at.desc())).scalars():
        version = (row.lineage or {}).get("dataset", {}).get("dataset_version_id")
        if version and version not in seen:
            seen[version] = {"dataset_version_id": version, "result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat(), "summary": row.summary}
    return list(seen.values())


def run_parameters(session: Session, run_id: str) -> dict[str, Any]:
    run = session.get(WorkflowRun, run_id)
    return dict(run.parameters or {}) if run else {}


def harmonised_pseudobulk(session: Session, run_id: str | None = None) -> tuple[Any, dict[str, Any]] | None:
    """The newest (or a given run's) harmonised pseudobulk AnnData, verified against the SHA-256 in its run's passport.

    Returns ``(adata, ref)`` or None when no run exists. Raises ReadinessError when the file changed since the run.
    """
    import anndata as ad

    from genesis_x_core.errors import ReadinessError
    from genesis_x_provenance import resolve_uri
    from genesis_x_provenance.core import sha256_file

    query = select(Result).where(Result.result_type == "harmonised_pseudobulk")
    if run_id:
        query = query.where(Result.run_id == run_id)
    for row in session.execute(query.order_by(Result.created_at.desc()).limit(10)).scalars():
        try:
            report = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        h5 = report.parent / "harmonised-pseudobulk.h5ad"
        passport = report.parent / "reproducibility-passport.json"
        if not h5.is_file() or not passport.is_file():
            continue
        recorded = {o["uri"].rsplit("/", 1)[-1]: o["sha256"] for o in json.loads(passport.read_text(encoding="utf-8")).get("outputs", [])}
        if recorded.get(h5.name) != sha256_file(h5):
            raise ReadinessError("The harmonised pseudobulk file changed since its run; refusing to use it.", details={"run_id": row.run_id})
        return ad.read_h5ad(h5), {"run_id": row.run_id, "result_id": row.id, "sha256": recorded[h5.name], "uri": f"results://{row.run_id}/{h5.name}"}
    return None
