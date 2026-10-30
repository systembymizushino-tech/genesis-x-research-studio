"""/api/v1/workflows: definitions, templates and runs (submit, inspect, cancel, rerun)."""
from __future__ import annotations

from fastapi import APIRouter, Header, Request
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import RunSubmit
from app.services.jobs import submit_job
from genesis_x_core.storage.orm import WorkflowRun
from genesis_x_governance.permissions import require
from genesis_x_workflows import engine
from genesis_x_workflows.definitions import get_workflow, list_workflows
from workflows.templates import load_templates

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/definitions")
def definitions(principal: PrincipalDep) -> dict:
    require(principal, "workflow.read")
    return {"items": [w.describe() for w in list_workflows()]}


@router.get("/definitions/{workflow_id}")
def definition(workflow_id: str, principal: PrincipalDep) -> dict:
    require(principal, "workflow.read")
    return get_workflow(workflow_id).describe()


@router.get("/templates")
def templates(principal: PrincipalDep) -> dict:
    require(principal, "workflow.read")
    return {"items": load_templates(), "note": "Blueprint workflows 1-6. Stages with implemented_by=null are planned."}


@router.post("/runs", status_code=202)
def submit(body: RunSubmit, request: Request, principal: PrincipalDep, idempotency_key: str | None = Header(default=None)) -> dict:
    return submit_job(request, principal, body.workflow_id, inputs=body.inputs, parameters=body.parameters, idempotency_key=idempotency_key, project_id=body.project_id)


@router.get("/runs")
def list_runs(principal: PrincipalDep, uow: UowDep, state: str | None = None, workflow_id: str | None = None, limit: int = 50) -> dict:
    require(principal, "workflow.read")
    stmt = select(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(min(limit, 200))
    if state:
        stmt = stmt.where(WorkflowRun.state == state)
    if workflow_id:
        stmt = stmt.where(WorkflowRun.workflow_id == workflow_id)
    with uow() as session:
        items = [S.run(r, with_steps=False) for r in session.execute(stmt).scalars()]
    return {"items": items, "count": len(items)}


@router.get("/runs/{run_id}")
def get_run(run_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "workflow.read")
    with uow() as session:
        return S.run(engine.get_run(session, run_id))


@router.post("/runs/{run_id}/cancel")
def cancel(run_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return S.run(engine.cancel(session, principal, run_id))


@router.post("/runs/{run_id}/rerun", status_code=202)
def rerun(run_id: str, request: Request, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        new_run = engine.rerun(session, principal, run_id)
        new_id = new_run.id
    if request.app.state.settings.inline_worker:
        engine.run_pending(request.app.state.session_factory)
    with uow() as session:
        return S.run(engine.get_run(session, new_id))
