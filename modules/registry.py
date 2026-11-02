"""Load and validate the module status registry; sync it into the database."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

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
    number: int  # the master build prompt's domain number, 1-25 (F2 shares 6 with F)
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


class Dependency(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    status: Literal["available", "registered", "missing", "not_configured", "unavailable"]
    note: str = ""


class Acceptance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    criterion: str
    result: Literal["passed", "failed", "not_evaluated"]
    evidence: str = ""  # a test, document or result that shows it


class ModuleManifest(BaseModel):
    """``modules/<domain>/module.yaml``: what a domain module is, what it implements, how it is validated and what it still lacks."""
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.0"]
    number: int
    id: str
    name: str
    additional_module: str | None
    status: ModuleStatus
    validation_status: Literal["not_started", "software_tested", "evaluated_exploratory", "validated_for_scope"]
    version: str
    api_namespace: str | None
    dashboard: str | None
    source: list[str]
    workflows: list[str] = []
    schemas: list[str] = []
    config: str | None
    tests: list[str] = []
    example: str | None
    datasets: list[Dependency] = []
    dependencies: list[Dependency] = []
    implemented: list[str] = []
    gaps: list[str] = []
    known_limitations: list[str] = []
    acceptance: list[Acceptance] = []


MODULES_DIR = Path(__file__).parent


def load_manifests() -> list[ModuleManifest]:
    """Every ``modules/domain_*/module.yaml``, validated, in domain order."""
    out = []
    for path in sorted(MODULES_DIR.glob("domain_*/module.yaml")):
        out.append(ModuleManifest.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))))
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


# Modules whose workflows write result files with a declared schema (modules/<domain>/schemas.py).
SCHEMA_MODULES = (
    "modules.domain_01_biological_data.schemas",
    "modules.domain_02_age_x.schemas",
    "modules.domain_03_omni_genome_x.schemas",
    "modules.domain_04_causal_biology.schemas",
    "modules.domain_08_experimental_science.schemas",
    "modules.domain_09_quantum_research.schemas",
    "modules.domain_11_knowledge_graph.schemas",
    "modules.domain_18_model_reliability.schemas",
    "modules.domain_19_scientific_integrity.schemas",
    "modules.domain_22_lab_automation.schemas",
    "modules.domain_23_manufacturing.schemas",
    "modules.domain_24_research_orchestration.schemas",
    "modules.domain_25_frontier_research.schemas",
)


def result_schemas() -> dict[str, Any]:
    """Result type -> schema model, across every module that declares one."""
    import importlib

    out: dict[str, Any] = {}
    for name in SCHEMA_MODULES:
        out |= getattr(importlib.import_module(name), "RESULT_SCHEMAS", {})
    return out
