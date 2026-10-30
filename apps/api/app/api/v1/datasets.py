"""/api/v1/datasets: register, inspect and validate datasets."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Header, Request

from app.dependencies import PrincipalDep, SettingsDep, UowDep
from app.schemas import serializers as S
from app.schemas.requests import DatasetCreate, DatasetVersionCreate, QCRequest
from app.services.idempotency import idempotent
from app.services.jobs import submit_job
from genesis_x_core.errors import PermissionDeniedError
from genesis_x_data import registry
from genesis_x_governance.permissions import require

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("")
def list_datasets(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        items = [S.dataset(d) for d in registry.list_datasets(session)]
    return {"items": items, "count": len(items)}


@router.post("", status_code=201)
def create_dataset(body: DatasetCreate, principal: PrincipalDep, uow: UowDep, idempotency_key: str | None = Header(default=None)) -> dict:
    with uow() as session:
        return idempotent(session, principal, idempotency_key, "POST /datasets", body.model_dump(mode="json"),
                          lambda: S.dataset(registry.register_dataset(session, principal, body.model_dump())))


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        return S.dataset(registry.get_dataset(session, dataset_id))


@router.post("/{dataset_id}/versions", status_code=201)
def add_version(dataset_id: str, body: DatasetVersionCreate, principal: PrincipalDep, settings: SettingsDep, uow: UowDep) -> dict:
    if "://" not in body.path and not settings.path_allowed(Path(body.path), kind="data"):
        raise PermissionDeniedError("Dataset paths must be inside GENESIS_DATA_ROOT.", code="path_not_allowed")
    with uow() as session:
        return S.dataset_version(registry.add_version(session, principal, dataset_id, body.model_dump()))


@router.get("/versions/{version_id}")
def get_version(version_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        return S.dataset_version(registry.get_version(session, version_id))


@router.post("/versions/{version_id}/verify")
def verify_version(version_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        return {"dataset_version_id": version_id, **registry.verify_checksum(registry.get_version(session, version_id))}


@router.post("/versions/{version_id}/qc", status_code=202)
def run_qc(version_id: str, body: QCRequest, request: Request, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.qc")
    with uow() as session:
        registry.get_version(session, version_id)
    return submit_job(request, principal, "data.dataset_qc", inputs={"dataset_version_id": version_id}, parameters=body.model_dump())
