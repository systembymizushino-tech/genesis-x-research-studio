"""Dataset registry: stable identity, permitted uses, versions and checksums."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.contracts import QCStatus
from genesis_x_core.errors import ConflictError, NotFoundError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import portable_uri, resolve_uri, sha256_file
from genesis_x_core.storage.orm import Dataset, DatasetVersion
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require


def register_dataset(session: Session, principal: Principal, data: dict[str, Any]) -> Dataset:
    require(principal, "dataset.register")
    if not data.get("license"):
        raise ValidationFailedError("A dataset must record its license (use 'unknown' explicitly if it is not yet established).")
    if session.execute(select(Dataset).where(Dataset.name == data["name"])).scalar_one_or_none():
        raise ConflictError(f"A dataset named '{data['name']}' already exists.")
    dataset = Dataset(
        id=new_id("dataset"),
        name=data["name"],
        source=data["source"],
        organism=data.get("organism"),
        tissue=data.get("tissue"),
        assay=data.get("assay"),
        license=data["license"],
        permitted_uses=list(data.get("permitted_uses") or ["research"]),
        steward=data.get("steward") or principal.name,
        description=data.get("description"),
    )
    session.add(dataset)
    session.flush()
    record_event(session, principal, "dataset.register", "dataset", dataset.id, details={"name": dataset.name})
    return dataset


def add_version(session: Session, principal: Principal, dataset_id: str, data: dict[str, Any]) -> DatasetVersion:
    """Register a version. The file is hashed when reachable; otherwise it is recorded as unverified."""
    require(principal, "dataset.register")
    dataset = get_dataset(session, dataset_id)
    if session.execute(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id, DatasetVersion.version == data["version"])).scalar_one_or_none():
        raise ConflictError(f"Dataset {dataset.name} already has version {data['version']}; versions are immutable.")
    raw = data["path"] if data.get("path") else data["uri"]
    try:
        path = resolve_uri(raw) if "://" in raw else Path(raw).expanduser()
    except ValueError:
        path = None
    reachable = bool(path and path.is_file())
    version = DatasetVersion(
        id=new_id("dataset_version"),
        dataset_id=dataset.id,
        version=data["version"],
        uri=portable_uri(path) if reachable else raw,
        checksum_sha256=sha256_file(path) if reachable else None,
        size_bytes=path.stat().st_size if reachable else None,
        data_schema=data.get("data_schema") or {},
        qc_status=QCStatus.NOT_RUN,
        lineage=data.get("lineage") or {},
    )
    session.add(version)
    session.flush()
    record_event(session, principal, "dataset.version.register", "dataset_version", version.id, details={"dataset": dataset.name, "version": version.version, "checksum_verified": reachable})
    return version


def get_dataset(session: Session, dataset_id: str) -> Dataset:
    dataset = session.get(Dataset, dataset_id)
    if dataset is None:
        raise NotFoundError(f"Dataset {dataset_id} not found.")
    return dataset


def get_version(session: Session, version_id: str) -> DatasetVersion:
    version = session.get(DatasetVersion, version_id)
    if version is None:
        raise NotFoundError(f"Dataset version {version_id} not found.")
    return version


def list_datasets(session: Session) -> list[Dataset]:
    return list(session.execute(select(Dataset).order_by(Dataset.created_at)).scalars())


def verify_checksum(version: DatasetVersion) -> dict[str, Any]:
    try:
        path = resolve_uri(version.uri)
    except ValueError as exc:
        return {"verified": False, "reason": str(exc)}
    if not path.is_file():
        return {"verified": False, "reason": "file not reachable from this host"}
    actual = sha256_file(path)
    if version.checksum_sha256 is None:
        return {"verified": False, "reason": "no checksum was recorded at registration", "actual": actual}
    return {"verified": actual == version.checksum_sha256, "expected": version.checksum_sha256, "actual": actual}


def resolve_version_path(version: DatasetVersion) -> Path:
    path = resolve_uri(version.uri)
    if not path.is_file():
        raise ValidationFailedError("Dataset file is not reachable from this host.", details={"dataset_version_id": version.id})
    return path
