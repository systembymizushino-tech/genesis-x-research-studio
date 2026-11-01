"""Workflow ``integrity.reproducibility_audit``: re-check every stored result, dataset, model artifact and the audit chain.

A result is only as trustworthy as the files it points to. The audit re-hashes every output named in
every reproducibility passport, every registered dataset file and model artifact, and recomputes the
tamper-evident audit chain. Anything that changed since it was recorded is reported, not repaired.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import DatasetVersion, ModelVersion, Result
from genesis_x_validation.reproducibility import ReproducibilityPassport, build_passport, verify_outputs
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow, results_root
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_19_scientific_integrity.config import defaults

RESULT_TYPE = "integrity_audit"
LIMITATIONS = [
    "Files on another host (for example a dataset registered on a different machine) are reported as unreachable, not as changed.",
    "A matching checksum shows a file is unchanged since it was recorded, not that its content was right in the first place.",
]


def _datasets(session) -> list[dict[str, Any]]:
    from genesis_x_data.registry import verify_checksum

    rows = []
    for v in session.execute(select(DatasetVersion).order_by(DatasetVersion.created_at)).scalars():
        check = verify_checksum(v)
        status = "verified" if check.get("verified") else ("changed" if check.get("actual") and check.get("expected") else "unreachable_or_unrecorded")
        rows.append({"kind": "dataset_version", "id": v.id, "uri": v.uri, "status": status, "detail": check.get("reason", "")})
    return rows


def _models(session) -> list[dict[str, Any]]:
    from genesis_x_core.errors import ConflictError
    from genesis_x_models.registry import verified_artifact_path

    rows = []
    for v in session.execute(select(ModelVersion).order_by(ModelVersion.created_at)).scalars():
        try:
            verified_artifact_path(v)
            status, detail = "verified", ""
        except ConflictError as exc:
            status = "changed" if exc.code == "artifact_checksum_mismatch" else "unreachable_or_unrecorded"
            detail = str(exc)
        except ValueError as exc:
            status, detail = "unreachable_or_unrecorded", str(exc)
        rows.append({"kind": "model_artifact", "id": v.id, "uri": v.artifact_uri, "status": status, "detail": detail})
    return rows


def _passports(session, skip_run: str) -> list[dict[str, Any]]:
    run_ids = sorted({r for (r,) in session.execute(select(Result.run_id).where(Result.run_id.is_not(None))).all() if r != skip_run})
    rows = []
    for run_id in run_ids:
        path = results_root() / run_id / "reproducibility-passport.json"
        if not path.is_file():
            rows.append({"kind": "passport", "id": run_id, "uri": f"results://{run_id}", "status": "no_passport", "detail": "no reproducibility passport on this host"})
            continue
        passport = ReproducibilityPassport.model_validate(json.loads(path.read_text(encoding="utf-8")))
        checks = verify_outputs(passport)
        changed = [c["uri"] for c in checks if not c["match"]]
        rows.append({"kind": "passport", "id": run_id, "uri": f"results://{run_id}/reproducibility-passport.json",
                     "status": "verified" if not changed else "changed", "detail": f"{len(checks) - len(changed)} of {len(checks)} outputs unchanged" + (f"; changed or missing: {', '.join(changed[:5])}" if changed else "")})
    return rows


def step_audit(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_governance.audit import verify_chain

    with session_scope(ctx.factory) as session:
        chain = verify_chain(session)
        rows = []
        if ctx.param("check_datasets"):
            rows += _datasets(session)
        if ctx.param("check_models"):
            rows += _models(session)
        if ctx.param("check_results"):
            rows += _passports(session, ctx.run_id)
    counts: dict[str, dict[str, int]] = {}
    for r in rows:
        counts.setdefault(r["kind"], {}).setdefault(r["status"], 0)
        counts[r["kind"]][r["status"]] += 1
    changed = [r for r in rows if r["status"] == "changed"]
    verdict = "intact" if chain["valid"] and not changed else "integrity_problem"
    report = {"status": "completed_integrity_audit", "verdict": verdict, "audit_chain": chain, "counts": counts, "changed": changed, "items": rows, "limitations": LIMITATIONS}
    paths = [write_json(ctx.workdir / "integrity-audit.json", report), write_csv(ctx.workdir / "integrity-audit.csv", rows or [{"kind": "", "id": "", "uri": "", "status": "", "detail": ""}])]
    passport = build_passport(inputs=[], outputs=paths, configuration={k: ctx.param(k) for k in defaults("integrity.reproducibility_audit")}, limitations=LIMITATIONS,
                              establishes=["Whether recorded files and the audit chain are unchanged since they were written."],
                              does_not_establish=["That any result is scientifically correct."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type=RESULT_TYPE, path=paths[0], summary={"verdict": verdict, "audit_chain_valid": chain["valid"], "changed": len(changed), "checked": len(rows)},
                  lineage={"checked": counts})
    return {"verdict": verdict, "changed": len(changed), "checked": len(rows)}


def register() -> None:
    register_workflow(WorkflowDef(
        id="integrity.reproducibility_audit", version="1.0", title="Reproducibility audit: re-check results, datasets, models and the audit chain", module="integrity",
        default_parameters=defaults("integrity.reproducibility_audit"),
        steps=(StepDef("audit", step_audit, description="Re-hash recorded outputs, dataset files and model artifacts; recompute the audit chain"),),
        description="Reports anything that changed after it was recorded. It never repairs or overwrites.",
    ))


def latest_audit(session) -> dict[str, Any] | None:
    from genesis_x_provenance import resolve_uri

    for row in session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc()).limit(10)).scalars():
        try:
            path = resolve_uri(row.payload_uri)
        except ValueError:
            continue
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")) | {"result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat()}
    return None
