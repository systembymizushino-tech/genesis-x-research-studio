"""ORM rows -> versioned contract records (genesis_x_core.entities)."""
from __future__ import annotations

from typing import Any

from genesis_x_core import entities as E
from genesis_x_core.storage import orm


def dataset_version(v: orm.DatasetVersion) -> dict[str, Any]:
    return E.DatasetVersionRecord(
        id=v.id, dataset_id=v.dataset_id, version=v.version, uri=v.uri, checksum_sha256=v.checksum_sha256, size_bytes=v.size_bytes,
        qc_status=v.qc_status, qc_report=v.qc_report or {}, data_schema=v.data_schema or {}, lineage=v.lineage or {}, created_at=v.created_at,
    ).model_dump(mode="json")


def dataset(d: orm.Dataset, *, with_versions: bool = True) -> dict[str, Any]:
    return E.DatasetRecord(
        id=d.id, name=d.name, source=d.source, organism=d.organism, tissue=d.tissue, assay=d.assay, license=d.license,
        permitted_uses=d.permitted_uses or [], steward=d.steward, description=d.description, created_at=d.created_at,
        versions=[E.DatasetVersionRecord.model_validate(dataset_version(v)) for v in d.versions] if with_versions else [],
    ).model_dump(mode="json")


def claim(c: orm.Claim) -> dict[str, Any]:
    return E.ClaimRecord(
        id=c.id, project_id=c.project_id, statement=c.statement, claim_type=c.claim_type, status=c.status, maturity=c.maturity,
        context=E.ScientificContext.model_validate(c.context or {}), method=c.method, quality=c.quality or {}, alternatives=c.alternatives or [],
        uncertainty=c.uncertainty, next_step=c.next_step, provenance=c.provenance or {}, created_by=c.created_by, created_at=c.created_at,
    ).model_dump(mode="json")


def source(s: orm.EvidenceSource) -> dict[str, Any]:
    return E.EvidenceSourceRecord(
        id=s.id, source_type=s.source_type, citation=s.citation, uri=s.uri, dataset_version_id=s.dataset_version_id,
        independence_group=s.independence_group, context=E.ScientificContext.model_validate(s.context or {}),
        access_restrictions=s.access_restrictions, source_date=s.source_date,
    ).model_dump(mode="json")


def link(link_row: orm.EvidenceLink) -> dict[str, Any]:
    return E.EvidenceLinkRecord(
        id=link_row.id, claim_id=link_row.claim_id, source_id=link_row.source_id, relation=link_row.relation,
        strength=link_row.strength, limitations=link_row.limitations, created_by=link_row.created_by,
    ).model_dump(mode="json")


def model_version(v: orm.ModelVersion) -> dict[str, Any]:
    validation = {k: v.validation.get(k) for k in ("status", "independent_validation", "summary") if k in (v.validation or {})}
    return E.ModelVersionRecord(
        id=v.id, model_id=v.model_id, version=v.version, lifecycle=v.lifecycle, artifact_uri=v.artifact_uri, artifact_sha256=v.artifact_sha256,
        configuration=v.configuration or {}, training_data=v.training_data or [], dependencies=v.dependencies or {},
        inference_contract=v.inference_contract or {}, validation=E.ModelValidation.model_validate(validation), limitations=v.limitations or [],
        history=v.history or [], created_at=v.created_at,
    ).model_dump(mode="json") | {"validation_scope": (v.validation or {}).get("scope")}


def model(m: orm.Model) -> dict[str, Any]:
    record = E.ModelRecord(id=m.id, name=m.name, module=m.module, task=m.task, intended_use=m.intended_use, owner=m.owner).model_dump(mode="json")
    record["versions"] = [model_version(v) for v in m.versions]
    return record


def evaluation(e: orm.ModelEvaluation) -> dict[str, Any]:
    return E.ModelEvaluationRecord(
        id=e.id, model_version_id=e.model_version_id, protocol=e.protocol, split_strategy=e.split_strategy, leakage_controls=e.leakage_controls or [],
        baseline=e.baseline or {}, metrics=e.metrics or {}, independent=e.independent, limitations=e.limitations or [], workflow_run_id=e.workflow_run_id,
    ).model_dump(mode="json")


def run(r: orm.WorkflowRun, *, with_steps: bool = True) -> dict[str, Any]:
    return E.WorkflowRunRecord(
        id=r.id, workflow_id=r.workflow_id, workflow_version=r.workflow_version, state=r.state, inputs=r.inputs or {}, parameters=r.parameters or {},
        outputs=r.outputs or {}, error=r.error, requested_by=r.requested_by, approval_id=r.approval_id, attempts=r.attempts, provenance=r.provenance or {},
        created_at=r.created_at, started_at=r.started_at, finished_at=r.finished_at,
        steps=[E.StepRunRecord(step_id=s.step_id, state=s.state, attempts=s.attempts, output=s.output, error=s.error, started_at=s.started_at, finished_at=s.finished_at) for s in r.steps] if with_steps else [],
    ).model_dump(mode="json")


def approval(a: orm.Approval) -> dict[str, Any]:
    return {
        "id": a.id, "action": a.action, "subject_type": a.subject_type, "subject_id": a.subject_id, "scope": a.scope, "reasons": a.reasons,
        "requested_by": a.requested_by, "approver": a.approver, "decision": a.decision, "rationale": a.rationale,
        "created_at": a.created_at.isoformat(), "decided_at": a.decided_at.isoformat() if a.decided_at else None,
    }


def audit_event(e: orm.AuditEvent) -> dict[str, Any]:
    return {
        "seq": e.seq, "id": e.id, "actor": e.actor, "actor_role": e.actor_role, "operation": e.operation, "object_type": e.object_type,
        "object_id": e.object_id, "outcome": e.outcome, "details": e.details, "created_at": e.created_at.isoformat(), "hash": e.hash,
    }


def result(r: orm.Result) -> dict[str, Any]:
    return {"id": r.id, "run_id": r.run_id, "model_version_id": r.model_version_id, "result_type": r.result_type, "payload_uri": r.payload_uri,
            "payload_sha256": r.payload_sha256, "summary": r.summary, "lineage": r.lineage, "created_at": r.created_at.isoformat()}
