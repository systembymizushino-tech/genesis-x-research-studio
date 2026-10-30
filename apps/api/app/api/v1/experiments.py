"""/api/v1/experiments: experiment records and the fail-closed readiness gate."""
from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas.requests import ExperimentCreate
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import DatasetVersion, Experiment
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import require
from modules.experimental_science.readiness import ExperimentSpec, ReadinessReport, SimulationResponse, assess_readiness, simulate

router = APIRouter(prefix="/experiments", tags=["experiments"])


def _experiment(e: Experiment) -> dict:
    return {"id": e.id, "project_id": e.project_id, "title": e.title, "protocol_version": e.protocol_version, "design": e.design,
            "controls": e.controls, "approval_id": e.approval_id, "status": e.status, "created_at": e.created_at.isoformat()}


@router.get("")
def list_experiments(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        items = [_experiment(e) for e in session.execute(select(Experiment).order_by(Experiment.created_at.desc()).limit(200)).scalars()]
    return {"items": items, "count": len(items)}


@router.post("", status_code=201)
def create_experiment(body: ExperimentCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.create")
    with uow() as session:
        experiment = Experiment(id=new_id("experiment"), **body.model_dump(), status="draft")
        session.add(experiment)
        session.flush()
        record_event(session, principal, "experiment.create", "experiment", experiment.id)
        return _experiment(experiment)


def _readiness(session, spec: ExperimentSpec) -> ReadinessReport:
    qc = None
    if spec.data.dataset_version_id:
        version = session.get(DatasetVersion, spec.data.dataset_version_id)
        qc = version.qc_status if version else None
    return assess_readiness(spec, dataset_qc_status=qc, perturbation_model_available=False)


@router.post("/validate", response_model=ReadinessReport)
def validate(spec: ExperimentSpec, principal: PrincipalDep, uow: UowDep) -> ReadinessReport:
    require(principal, "experiment.read")
    with uow() as session:
        return _readiness(session, spec)


@router.post("/simulate", response_model=SimulationResponse)
def simulate_experiment(spec: ExperimentSpec, principal: PrincipalDep, uow: UowDep) -> SimulationResponse:
    """Fail closed: never fabricate predictions when no eligible model exists."""
    require(principal, "experiment.read")
    with uow() as session:
        return simulate(spec, _readiness(session, spec))
