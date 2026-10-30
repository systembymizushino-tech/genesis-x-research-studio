"""Versioned contracts for the canonical scientific entities (blueprint 5.1).

These Pydantic models are the single source of truth for the JSON Schemas in
``schemas/*.schema.json`` (regenerate with ``python scripts/export_schemas.py``;
a contract test fails when the files drift) and for API responses.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from genesis_x_core.contracts import (
    ClaimStatus,
    ClaimType,
    EvidenceMaturity,
    EvidenceRelation,
    EvidenceType,
    GenesisContract,
    JobState,
    ModelLifecycle,
    QCStatus,
    ValidationStatus,
)


class ScientificContext(GenesisContract):
    organism: str | None = None
    tissue: str | None = None
    cell_type: str | None = None
    assay: str | None = None
    cohort: str | None = None


class DatasetVersionRecord(GenesisContract):
    id: str
    dataset_id: str
    version: str
    uri: str = Field(description="Portable URI, e.g. data://processed/x.h5ad, never a machine-specific absolute path when a root is configured.")
    checksum_sha256: str | None = Field(description="Null means the file was not reachable at registration and is unverified.")
    size_bytes: int | None
    qc_status: QCStatus
    qc_report: dict[str, Any] = {}
    data_schema: dict[str, Any] = {}
    lineage: dict[str, Any] = {}
    created_at: datetime


class DatasetRecord(GenesisContract):
    id: str
    name: str
    source: str
    organism: str | None
    tissue: str | None
    assay: str | None
    license: str
    permitted_uses: list[str]
    steward: str
    description: str | None = None
    created_at: datetime
    versions: list[DatasetVersionRecord] = []


class ClaimRecord(GenesisContract):
    """A claim or hypothesis with its structured evidence state (blueprint section 6)."""

    id: str
    project_id: str | None = None
    statement: str
    claim_type: ClaimType
    status: ClaimStatus
    maturity: EvidenceMaturity
    context: ScientificContext
    method: str | None = None
    quality: dict[str, Any] = {}
    alternatives: list[str] = []
    uncertainty: str | None = None
    next_step: str | None = None
    provenance: dict[str, Any] = {}
    created_by: str
    created_at: datetime


class EvidenceSourceRecord(GenesisContract):
    id: str
    source_type: EvidenceType
    citation: str
    uri: str | None = None
    dataset_version_id: str | None = None
    independence_group: str = Field(description="Sources sharing a group (same lab, cohort or dataset) are not independent of each other.")
    context: ScientificContext
    access_restrictions: str | None = None
    source_date: str | None = None


class EvidenceLinkRecord(GenesisContract):
    id: str
    claim_id: str
    source_id: str
    relation: EvidenceRelation
    strength: str
    limitations: str | None = None
    created_by: str


class TargetRecord(GenesisContract):
    id: str
    identifier: str = Field(description="Stable biological identifier, e.g. ENSMUSG..., UniProt accession.")
    symbol: str | None = None
    species: str
    annotations: dict[str, Any] = {}


class CompoundRecord(GenesisContract):
    id: str
    canonical_identifier: str = Field(description="Canonical chemical identifier, e.g. an InChIKey.")
    structure: str | None = None
    provenance: dict[str, Any] = {}
    properties: dict[str, Any] = {}


class ExperimentRecord(GenesisContract):
    id: str
    project_id: str | None = None
    title: str
    protocol_version: str | None = None
    design: dict[str, Any] = {}
    controls: dict[str, Any] = {}
    approval_id: str | None = None
    status: str


class ModelEvaluationRecord(GenesisContract):
    id: str
    model_version_id: str
    protocol: str
    split_strategy: str
    leakage_controls: list[str]
    baseline: dict[str, Any]
    metrics: dict[str, Any]
    independent: bool
    limitations: list[str]
    workflow_run_id: str | None = None


class ModelValidation(GenesisContract):
    status: ValidationStatus = ValidationStatus.EXPLORATORY
    independent_validation: bool = False
    summary: str | None = None


class ModelVersionRecord(GenesisContract):
    id: str
    model_id: str
    version: str
    lifecycle: ModelLifecycle
    artifact_uri: str
    artifact_sha256: str | None
    configuration: dict[str, Any] = {}
    training_data: list[str] = []
    dependencies: dict[str, Any] = {}
    inference_contract: dict[str, Any] = {}
    validation: ModelValidation
    limitations: list[str] = []
    history: list[dict[str, Any]] = []
    created_at: datetime


class ModelRecord(GenesisContract):
    id: str
    name: str
    module: str
    task: str
    intended_use: str
    owner: str
    versions: list[ModelVersionRecord] = []


class StepRunRecord(GenesisContract):
    step_id: str
    state: JobState
    attempts: int
    output: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class WorkflowRunRecord(GenesisContract):
    id: str
    workflow_id: str
    workflow_version: str
    state: JobState
    inputs: dict[str, Any]
    parameters: dict[str, Any]
    outputs: dict[str, Any]
    error: dict[str, Any] | None = None
    requested_by: str
    approval_id: str | None = None
    attempts: int
    provenance: dict[str, Any] = {}
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    steps: list[StepRunRecord] = []


SCHEMA_EXPORTS: dict[str, type[GenesisContract]] = {
    "dataset": DatasetRecord,
    "experiment": ExperimentRecord,
    "model": ModelRecord,
    "evidence": EvidenceSourceRecord,
    "evidence_link": EvidenceLinkRecord,
    "hypothesis": ClaimRecord,
    "target": TargetRecord,
    "compound": CompoundRecord,
    "workflow": WorkflowRunRecord,
}
