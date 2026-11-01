"""Load a registered dataset version for analysis: never a bare path, never a file whose checksum changed."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import sessionmaker

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope


def verified_dataset(factory: sessionmaker, version_id: str) -> tuple[Path, dict[str, Any]]:
    """The file of a registered version and its reference (ids, URI, checksum); refuses a file that no longer matches its checksum."""
    from genesis_x_data.registry import get_version, resolve_version_path, verify_checksum

    with session_scope(factory) as session:
        version = get_version(session, version_id)
        check = verify_checksum(version)
        if version.checksum_sha256 and not check.get("verified"):
            raise ReadinessError("Dataset file does not match its registered checksum; refusing to analyse it.", details=check)
        path = resolve_version_path(version)
        ref = {"dataset_version_id": version.id, "dataset_id": version.dataset_id, "version": version.version, "uri": version.uri, "sha256": version.checksum_sha256}
    return path, ref


def load_anndata(factory: sessionmaker, version_id: str, required_columns: Iterable[str]) -> tuple[Any, dict[str, Any], Path]:
    """Open a registered H5AD read-only and check the observation columns an analysis needs."""
    from genesis_x_data.ingestion import open_h5ad_readonly

    path, ref = verified_dataset(factory, version_id)
    adata, description = open_h5ad_readonly(path)
    for column in required_columns:
        if column not in adata.obs.columns:
            raise ReadinessError(f"Column '{column}' not found in obs.", details={"available": description["observation_columns"]})
    return adata, ref | {"description": description}, path
