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
