"""Load and validate the module status registry; sync it into the database."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from genesis_x_core.contracts import ModuleStatus
from genesis_x_core.storage.orm import ModuleRecord

CATALOG_PATH = Path(__file__).with_name("catalog.yaml")


class ServiceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    status: ModuleStatus
    location: str | None
    implemented: list[str] = []
    gaps: list[str] = []


class DomainEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    status: ModuleStatus
    location: str | None
    api_namespace: str | None
    additional_module: str | None
    layer: str


class BaselineEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    status: ModuleStatus
    note: str


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str
    updated: str
    services: list[ServiceEntry]
    domains: list[DomainEntry]
    baseline: list[BaselineEntry]

    def domain_by_namespace(self, namespace: str) -> DomainEntry | None:
        return next((d for d in self.domains if d.api_namespace == namespace), None)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for entry in [*self.services, *self.domains]:
            out[entry.status.value] = out.get(entry.status.value, 0) + 1
        return out


@lru_cache(maxsize=1)
def load_catalog(path: str | None = None) -> Catalog:
    raw: dict[str, Any] = yaml.safe_load(Path(path or CATALOG_PATH).read_text(encoding="utf-8"))
    return Catalog.model_validate(raw)


def sync_to_db(session: Session, catalog: Catalog | None = None) -> int:
    catalog = catalog or load_catalog()
    count = 0
    for kind, entries in (("service", catalog.services), ("domain", catalog.domains), ("baseline", catalog.baseline)):
        for entry in entries:
            record = session.get(ModuleRecord, entry.id) or ModuleRecord(id=entry.id, kind=kind)
            record.kind = kind
            record.name = entry.name
            record.status = entry.status.value
            record.location = getattr(entry, "location", None)
            record.api_namespace = getattr(entry, "api_namespace", None)
            session.add(record)
            count += 1
    session.flush()
    return count
