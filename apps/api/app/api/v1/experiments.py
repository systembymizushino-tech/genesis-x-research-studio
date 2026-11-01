"""/api/v1/experiments: experiment records, the readiness gate, the Experiment Value Calculator and closed-loop learning."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import Body, ExperimentCreate
from genesis_x_core.errors import NotFoundError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import DatasetVersion, Experiment
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import require
from modules.domain_08_experimental_science import closed_loop, service
from modules.domain_08_experimental_science import value as V
from modules.domain_08_experimental_science.readiness import ExperimentSpec, ReadinessReport, SimulationResponse, assess_readiness, simulate
from modules.domain_08_experimental_science.workflows import LIMITATIONS

router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.get("")
def list_experiments(principal: PrincipalDep, uow: UowDep, kind: str | None = None) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        q = select(Experiment).order_by(Experiment.created_at.desc()).limit(200)
        if kind:
            q = q.where(Experiment.kind == kind)
        items = [service.experiment_view(session, e) for e in session.execute(q).scalars()]
    return {"items": items, "count": len(items)}


@router.post("", status_code=201)
def create_experiment(body: ExperimentCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.create")
    with uow() as session:
        experiment = Experiment(id=new_id("experiment"), **body.model_dump(), status="draft")
        session.add(experiment)
        session.flush()
        record_event(session, principal, "experiment.create", "experiment", experiment.id)
        return service.experiment_view(session, experiment)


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


# --- Experiment Value Calculator -------------------------------------------------------------

@router.get("/value")
def value_ranking(principal: PrincipalDep, uow: UowDep, result_id: str | None = None) -> dict:
    """The newest ranking of candidate experiments by expected information per unit cost, with the experiments planned from it."""
    require(principal, "experiment.read")
    with uow() as session:
        loaded = service.ranking(session, result_id)
        planned = [service.experiment_view(session, e) for e in session.execute(
            select(Experiment).where(Experiment.kind == "experiment").order_by(Experiment.created_at.desc()).limit(200)).scalars()
            if (e.design or {}).get("candidate_id")]
    if loaded is None:
        return {"available": False, "planned": planned, "limitations": LIMITATIONS,
                "message": "No ranking yet. Run: genesis-x run experiments.value_ranking --dataset tms_liver_smartseq2 (after aging.gene_stability_audit and causal.falsification_battery)."}
    return {"available": True, **loaded, "planned": planned}


class ValueQuestion(Body):
    prior: float = Field(gt=0, lt=1, description="Probability the claim is true before the experiment.")
    alpha: float = Field(default=0.05, gt=0, lt=0.5)
    cost: float = Field(gt=0, description="Cost in the units of configs/experiments/costs.yaml.")
    weeks: float = Field(default=4, ge=0)
    power: float | None = Field(default=None, gt=0, le=1, description="Give the power directly, or an effect size and group size.")
    effect_size_d: float | None = Field(default=None, description="Standardised effect (Cohen's d) for a two-group comparison.")
    n_per_group: int | None = Field(default=None, ge=2, le=1000)


@router.post("/value/evaluate")
def evaluate(body: ValueQuestion, principal: PrincipalDep) -> dict:
    """Value one proposed experiment: power, posterior after each outcome, expected bits and bits per 100 cost units."""
    require(principal, "experiment.read")
    power = body.power
    extra: dict[str, Any] = {}
    if power is None:
        if body.effect_size_d is None or body.n_per_group is None:
            raise ValidationFailedError("Give either power, or effect_size_d with n_per_group.")
        power = V.power_two_sample(body.effect_size_d, body.n_per_group, body.alpha)
        extra = {"effect_size_d": body.effect_size_d, "n_per_group": body.n_per_group, "n_for_80_percent_power": V.required_n(body.effect_size_d, 0.8, body.alpha)}
    return V.evaluate(prior=body.prior, power=power, alpha=body.alpha, cost=body.cost, weeks=body.weeks) | extra


class PlanFromCandidate(Body):
    result_id: str | None = Field(default=None, description="Ranking result to plan from; the newest one when omitted.")


@router.post("/value/candidates/{candidate_id}/plan", status_code=201)
def plan_candidate(candidate_id: str, body: PlanFromCandidate, principal: PrincipalDep, uow: UowDep) -> dict:
    """Create a planned experiment from a ranked candidate, carrying its claim, pre-registered test, prior and power."""
    with uow() as session:
        loaded = service.ranking(session, body.result_id)
        if loaded is None:
            raise NotFoundError("No experiment-value ranking to plan from.")
        candidate = next((c for c in loaded["candidates"] if c["id"] == candidate_id), None)
        if candidate is None:
            raise NotFoundError(f"Ranking {loaded['result_id']} has no candidate '{candidate_id}'.")
        experiment = closed_loop.experiment_from_candidate(session, principal, candidate, ranking_result_id=loaded["result_id"])
        return service.experiment_view(session, experiment)


# --- Observations and closed-loop learning --------------------------------------------------

@router.get("/{experiment_id}")
def get_experiment(experiment_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        experiment = session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment {experiment_id} not found.")
        return service.experiment_view(session, experiment, observations=True)


class ObservationIn(Body):
    measurement: str = Field(min_length=1, max_length=200)
    value: float | None = None
    unit: str | None = Field(default=None, max_length=40)
    conditions: dict[str, Any] = Field(default_factory=dict, description="For example {\"group\": \"old\", \"animal\": \"M12\"}.")
    replicate: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=2000)


class ObservationsIn(Body):
    items: list[ObservationIn] = Field(min_length=1, max_length=5000)


@router.post("/{experiment_id}/observations", status_code=201)
def add_observations(experiment_id: str, body: ObservationsIn, principal: PrincipalDep, uow: UowDep) -> dict:
    """Record measurements; non-finite values are kept but marked failed and left out of analysis."""
    with uow() as session:
        rows = closed_loop.record_observations(session, principal, experiment_id, [o.model_dump() for o in body.items])
        return {"recorded": len(rows), "failed_quality": sum(r.quality_status != "passed" for r in rows)}


class ConcludeIn(Body):
    claim_id: str | None = Field(default=None, description="Existing claim to attach the outcome to; omit to use the candidate's claim.")


@router.post("/{experiment_id}/conclude")
def conclude(experiment_id: str, body: ConcludeIn, principal: PrincipalDep, uow: UowDep) -> dict:
    """Run the pre-registered test, update the belief by Bayes' rule and attach the outcome to the claim as experimental evidence."""
    with uow() as session:
        out = closed_loop.conclude(session, principal, experiment_id, claim_id=body.claim_id)
        from genesis_x_evidence.service import get_claim

        return out | {"claim": S.claim(get_claim(session, out["claim_id"]))}
