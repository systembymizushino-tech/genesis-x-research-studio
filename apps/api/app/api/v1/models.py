"""/api/v1/models: model metadata, versions, evaluation records and lifecycle."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from sqlalchemy import select

from app.dependencies import PrincipalDep, SettingsDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import EvaluationCreate, LifecycleTransition, ModelCreate, ModelVersionCreate
from genesis_x_core.errors import PermissionDeniedError
from genesis_x_core.storage.orm import ModelEvaluation
from genesis_x_governance.permissions import require
from genesis_x_models import registry

router = APIRouter(prefix="/models", tags=["models"])


@router.get("")
def list_models(principal: PrincipalDep, uow: UowDep, module: str | None = None) -> dict:
    require(principal, "model.read")
    with uow() as session:
        items = [S.model(m) for m in registry.list_models(session, module)]
    return {"items": items, "count": len(items), "note": "Presence in the registry does not authorize use; check each version's lifecycle."}


@router.post("", status_code=201)
def create_model(body: ModelCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return S.model(registry.register_model(session, principal, body.model_dump()))


@router.get("/{model_id}")
def get_model(model_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "model.read")
    with uow() as session:
        return S.model(registry.get_model(session, model_id))


@router.post("/{model_id}/versions", status_code=201)
def add_version(model_id: str, body: ModelVersionCreate, principal: PrincipalDep, settings: SettingsDep, uow: UowDep) -> dict:
    if not settings.path_allowed(Path(body.artifact_path), kind="artifacts"):
        raise PermissionDeniedError("Model artifacts must be inside GENESIS_ARTIFACTS_ROOT.", code="path_not_allowed")
    with uow() as session:
        return S.model_version(registry.register_version(session, principal, model_id, body.model_dump()))


@router.get("/versions/{version_id}")
def get_version(version_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "model.read")
    with uow() as session:
        return S.model_version(registry.get_version(session, version_id))


@router.get("/versions/{version_id}/evaluations")
def list_evaluations(version_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "model.read")
    with uow() as session:
        registry.get_version(session, version_id)
        rows = session.execute(select(ModelEvaluation).where(ModelEvaluation.model_version_id == version_id)).scalars().all()
        return {"items": [S.evaluation(e) for e in rows]}


@router.post("/versions/{version_id}/evaluations", status_code=201)
def add_evaluation(version_id: str, body: EvaluationCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return S.evaluation(registry.record_evaluation(session, principal, version_id, body.model_dump()))


@router.post("/versions/{version_id}/transition")
def transition(version_id: str, body: LifecycleTransition, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return S.model_version(registry.transition(session, principal, version_id, body.target.value, rationale=body.rationale, validation=body.validation))
