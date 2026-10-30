"""Workflow engine: submission (with policy gate), resumable execution, cancellation.

States: queued -> running -> succeeded | failed | cancelled, plus
requires_approval when a human must authorize the run or a step first.
Each step commits separately, which is what makes runs resumable.
"""
from __future__ import annotations

import json
import traceback
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from genesis_x_core.contracts import TERMINAL_JOB_STATES, ApprovalDecision, JobState, Role
from genesis_x_core.errors import ConflictError, GenesisError, NotFoundError, PermissionDeniedError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import code_version, environment_snapshot, utcnow
from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import Approval, StepRun, WorkflowRun
from genesis_x_governance.approvals import is_approved, request_approval
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require
from genesis_x_governance.policies import ExecutionRequest, evaluate_execution
from genesis_x_workflows.definitions import CancelledError, StepContext, get_workflow, results_root

SYSTEM = Principal("genesis-x-engine", Role.SERVICE)


def submit(
    session: Session,
    principal: Principal,
    workflow_id: str,
    *,
    inputs: dict[str, Any],
    parameters: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    dataset_permitted_uses: list[list[str]] | None = None,
    project_id: str | None = None,
) -> WorkflowRun:
    require(principal, "workflow.submit")
    definition = get_workflow(workflow_id)
    missing = [name for name in definition.required_inputs if name not in inputs]
    if missing:
        raise ValidationFailedError(f"Missing required inputs: {missing}", details={"required_inputs": definition.required_inputs})
    if idempotency_key:
        existing = session.execute(
            select(WorkflowRun).where(
                WorkflowRun.idempotency_key == idempotency_key,
                WorkflowRun.requested_by == principal.name,
                WorkflowRun.workflow_id == workflow_id,
            )
        ).scalar_one_or_none()
        if existing:
            return existing

    decision = evaluate_execution(
        principal,
        ExecutionRequest(
            workflow_id=workflow_id,
            purpose=definition.purpose,
            consequential=definition.consequential,
            estimated_cost_units=definition.estimated_cost_units,
            dataset_permitted_uses=dataset_permitted_uses or [],
        ),
    )
    if decision.outcome == "deny":
        record_event(session, principal, "workflow.submit", "workflow", workflow_id, outcome="denied", details={"reasons": decision.reasons})
        raise PermissionDeniedError("Execution policy denied this workflow.", code="policy_denied", details={"reasons": decision.reasons})

    run = WorkflowRun(
        id=new_id("workflow_run"),
        workflow_id=definition.id,
        workflow_version=definition.version,
        project_id=project_id,
        state=JobState.QUEUED,
        inputs=inputs,
        parameters={**definition.default_parameters, **(parameters or {})},
        outputs={},
        requested_by=principal.name,
        idempotency_key=idempotency_key,
        provenance={"requested_by_role": str(principal.role), "policy": {"outcome": decision.outcome, "reasons": decision.reasons}},
    )
    session.add(run)
    session.flush()
    for position, step in enumerate(definition.order()):
        session.add(StepRun(id=new_id("step_run"), run_id=run.id, step_id=step.id, position=position, state=JobState.QUEUED))
    if decision.outcome == "requires_approval":
        approval = request_approval(session, principal, action=f"workflow.run:{workflow_id}", subject_type="workflow_run", subject_id=run.id, reasons=decision.reasons)
        run.approval_id = approval.id
        run.state = JobState.REQUIRES_APPROVAL
    session.flush()
    record_event(session, principal, "workflow.submit", "workflow_run", run.id, details={"workflow_id": workflow_id, "state": str(run.state)})
    return run


def get_run(session: Session, run_id: str) -> WorkflowRun:
    run = session.get(WorkflowRun, run_id)
    if run is None:
        raise NotFoundError(f"Workflow run {run_id} not found.")
    return run


def cancel(session: Session, principal: Principal, run_id: str) -> WorkflowRun:
    require(principal, "workflow.cancel")
    run = get_run(session, run_id)
    if JobState(run.state) in TERMINAL_JOB_STATES:
        raise ConflictError(f"Run {run_id} already finished ({run.state}).")
    if run.state in (JobState.QUEUED, JobState.REQUIRES_APPROVAL):
        run.state = JobState.CANCELLED
        run.finished_at = utcnow()
    else:
        run.cancel_requested = True
    session.flush()
    record_event(session, principal, "workflow.cancel", "workflow_run", run.id, details={"state": str(run.state)})
    return run


def rerun(session: Session, principal: Principal, run_id: str) -> WorkflowRun:
    """Reproducible rerun: same workflow version check, same inputs and parameters."""
    original = get_run(session, run_id)
    definition = get_workflow(original.workflow_id)
    if definition.version != original.workflow_version:
        raise ConflictError(
            f"Workflow {definition.id} is now version {definition.version}; original run used {original.workflow_version}.",
            details={"hint": "submit a new run explicitly to use the new version"},
        )
    run = submit(session, principal, original.workflow_id, inputs=original.inputs, parameters=original.parameters, project_id=original.project_id)
    run.provenance = {**run.provenance, "rerun_of": original.id}
    return run


def release_approved_runs(session: Session) -> list[str]:
    """Move runs whose run-level approval was granted back to the queue; reject the rest."""
    released = []
    runs = session.execute(select(WorkflowRun).where(WorkflowRun.state == JobState.REQUIRES_APPROVAL)).scalars().all()
    for run in runs:
        gated_step = session.execute(
            select(StepRun).where(StepRun.run_id == run.id, StepRun.state == JobState.REQUIRES_APPROVAL)
        ).scalars().first()
        if gated_step is not None:
            approval = session.execute(
                select(Approval).where(Approval.subject_type == "workflow_step", Approval.subject_id == gated_step.id).order_by(Approval.created_at.desc())
            ).scalars().first()
        else:
            approval = session.get(Approval, run.approval_id) if run.approval_id else None
        if approval is None:
            continue
        if is_approved(approval):
            run.state = JobState.QUEUED
            released.append(run.id)
        elif approval.decision == ApprovalDecision.REJECTED:
            run.state = JobState.CANCELLED
            run.error = {"code": "approval_rejected", "message": approval.rationale or "Approval was rejected."}
            run.finished_at = utcnow()
    session.flush()
    return released


def claim_next(session: Session) -> str | None:
    """Atomically move the oldest queued run to running and return its id."""
    release_approved_runs(session)
    candidates = session.execute(select(WorkflowRun.id).where(WorkflowRun.state == JobState.QUEUED).order_by(WorkflowRun.created_at).limit(5)).scalars().all()
    for run_id in candidates:
        result = session.execute(
            update(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.state == JobState.QUEUED).values(state=JobState.RUNNING)
        )
        if result.rowcount == 1:
            session.flush()
            return run_id
    return None


def _json_safe(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationFailedError("A workflow step must return a dict.")
    return json.loads(json.dumps(value, default=str))


def _error_payload(exc: BaseException) -> dict[str, Any]:
    if isinstance(exc, GenesisError):
        return exc.to_dict()
    return {"code": "step_failed", "message": f"{type(exc).__name__}: {str(exc)[:500]}"}


def execute(factory: sessionmaker[Session], run_id: str) -> str:
    """Run (or resume) a workflow run to completion, approval gate, failure or cancellation."""
    with session_scope(factory) as session:
        run = get_run(session, run_id)
        if run.state not in (JobState.QUEUED, JobState.RUNNING):
            return str(run.state)
        definition = get_workflow(run.workflow_id)
        if definition.version != run.workflow_version:
            run.state = JobState.FAILED
            run.error = {"code": "workflow_version_changed", "message": f"Run expects {run.workflow_version}, registry has {definition.version}."}
            run.finished_at = utcnow()
            return str(run.state)
        run.state = JobState.RUNNING
        run.started_at = run.started_at or utcnow()
        run.attempts += 1
        run.provenance = {**run.provenance, "code": code_version(), "environment": environment_snapshot()}
        requester = Principal(run.requested_by, Role(run.provenance.get("requested_by_role", Role.SERVICE)))
        inputs, parameters = dict(run.inputs), dict(run.parameters)

    workdir = results_root() / run_id
    workdir.mkdir(parents=True, exist_ok=True)
    upstream: dict[str, dict[str, Any]] = {}

    def cancel_requested() -> bool:
        with session_scope(factory) as s:
            return bool(get_run(s, run_id).cancel_requested)

    for step in definition.order():
        with session_scope(factory) as session:
            step_row = session.execute(select(StepRun).where(StepRun.run_id == run_id, StepRun.step_id == step.id)).scalar_one()
            if step_row.state == JobState.SUCCEEDED:
                upstream[step.id] = step_row.output or {}
                continue
            run = get_run(session, run_id)
            if run.cancel_requested:
                run.state, run.finished_at = JobState.CANCELLED, utcnow()
                record_event(session, SYSTEM, "workflow.cancelled", "workflow_run", run_id)
                return str(run.state)
            if step.requires_approval:
                approval = session.execute(
                    select(Approval).where(Approval.subject_type == "workflow_step", Approval.subject_id == step_row.id).order_by(Approval.created_at.desc())
                ).scalars().first()
                if approval is None:
                    request_approval(
                        session, requester, action=f"workflow.step:{definition.id}.{step.id}", subject_type="workflow_step", subject_id=step_row.id,
                        reasons=[f"step '{step.id}' requires human authorization"], scope={"run_id": run_id, "step_id": step.id},
                    )
                    step_row.state = JobState.REQUIRES_APPROVAL
                    run.state = JobState.REQUIRES_APPROVAL
                    return str(run.state)
                if approval.decision == ApprovalDecision.REJECTED:
                    step_row.state = JobState.CANCELLED
                    run.state, run.finished_at = JobState.CANCELLED, utcnow()
                    run.error = {"code": "approval_rejected", "message": approval.rationale or "Step approval rejected."}
                    return str(run.state)
                if not is_approved(approval):
                    step_row.state = JobState.REQUIRES_APPROVAL
                    run.state = JobState.REQUIRES_APPROVAL
                    return str(run.state)
            step_row.state, step_row.started_at = JobState.RUNNING, utcnow()

        context = StepContext(
            run_id=run_id, workflow_id=definition.id, inputs=inputs, parameters=parameters, upstream=dict(upstream),
            workdir=workdir, requested_by=requester.name, requested_by_role=str(requester.role), factory=factory,
            _cancel_check=cancel_requested,
        )
        output: dict[str, Any] | None = None
        error: dict[str, Any] | None = None
        attempts = 0
        cancelled = False
        for attempt in range(step.max_retries + 1):
            attempts = attempt + 1
            try:
                output = _json_safe(step.func(context))
                error = None
                break
            except CancelledError:
                cancelled = True
                break
            except Exception as exc:  # noqa: BLE001 - every failure is recorded, never swallowed
                error = _error_payload(exc)
                context.log(f"attempt {attempts} failed: {error['message']}")
                context.log(traceback.format_exc(limit=3))

        with session_scope(factory) as session:
            step_row = session.execute(select(StepRun).where(StepRun.run_id == run_id, StepRun.step_id == step.id)).scalar_one()
            run = get_run(session, run_id)
            step_row.attempts += attempts
            step_row.log = (step_row.log or "") + "\n".join(context._log)
            step_row.finished_at = utcnow()
            if cancelled:
                step_row.state = JobState.CANCELLED
                run.state, run.finished_at = JobState.CANCELLED, utcnow()
                return str(run.state)
            if error is not None:
                step_row.state, step_row.error = JobState.FAILED, error
                run.state, run.error, run.finished_at = JobState.FAILED, {"step_id": step.id, **error}, utcnow()
                record_event(session, SYSTEM, "workflow.failed", "workflow_run", run_id, outcome="failure", details={"step_id": step.id, "code": error["code"]})
                return str(run.state)
            step_row.state, step_row.output = JobState.SUCCEEDED, output
            upstream[step.id] = output or {}

    with session_scope(factory) as session:
        run = get_run(session, run_id)
        run.state, run.finished_at = JobState.SUCCEEDED, utcnow()
        run.outputs = {"steps": upstream, "final": upstream.get(definition.order()[-1].id, {})}
        record_event(session, SYSTEM, "workflow.succeeded", "workflow_run", run_id)
        return str(run.state)


def run_pending(factory: sessionmaker[Session], *, max_runs: int = 100) -> list[tuple[str, str]]:
    """Process queued runs until none remain (used by the worker and inline mode)."""
    finished = []
    for _ in range(max_runs):
        with session_scope(factory) as session:
            run_id = claim_next(session)
        if run_id is None:
            break
        finished.append((run_id, execute(factory, run_id)))
    return finished
