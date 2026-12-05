"""/api/v1/aging: AGE-X model health and age-stage prediction."""
from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import PrincipalDep, UowDep
from app.schemas.requests import AgingPredictionRequest
from genesis_x_governance.permissions import require
from genesis_x_workflows.definitions import list_workflows
from modules.domain_02_age_x import service

router = APIRouter(prefix="/aging", tags=["aging"])


@router.get("/health")
def health(principal: PrincipalDep, uow: UowDep, purpose: str = "research") -> dict:
    require(principal, "model.read")
    with uow() as session:
        return service.health(session, purpose)


@router.post("/predict")
def predict(body: AgingPredictionRequest, principal: PrincipalDep, uow: UowDep) -> dict:
    """Age-stage classification. Not a clinical prediction; see `limitations` in the response."""
    with uow() as session:
        return service.predict(session, principal, expression=body.expression, model_version_id=body.model_version_id, purpose=body.purpose)


@router.get("/workflows")
def workflows(principal: PrincipalDep) -> dict:
    require(principal, "workflow.read")
    return {"items": [w.describe() for w in list_workflows() if w.module == "aging"]}


def _newest(uow, result_type: str, hint: str) -> dict:
    from modules.domain_01_biological_data.service import latest

    with uow() as session:
        found = latest(session, result_type)
    return {"available": True, **found} if found else {"available": False, "message": f"Not run yet. Run: {hint}"}


@router.get("/atlas")
def atlas(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest Aging Mechanism Atlas: the twelve hallmarks with gene sets, evidence, expression with age and interventions."""
    require(principal, "evidence.read")
    return _newest(uow, "aging_mechanism_atlas", "genesis-x run aging.mechanism_atlas")


@router.get("/senescence")
def senescence(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest senescence and SASP scores by donor in every tissue and cell type."""
    require(principal, "evidence.read")
    return _newest(uow, "aging_senescence_scores", "genesis-x run aging.senescence_scores")


@router.get("/signatures")
def signatures(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest comparison of age-associated genes across tissues (shared and tissue-specific)."""
    require(principal, "evidence.read")
    return _newest(uow, "aging_tissue_signatures", "genesis-x run aging.tissue_signatures")


@router.get("/clock")
def clock(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest epigenetic clock: held-out error, acceleration by group, transfer check and the CpGs it uses."""
    require(principal, "model.read")
    return _newest(uow, "aging_methylation_clock", "genesis-x run aging.methylation_clock --dataset hannum_methylation")
