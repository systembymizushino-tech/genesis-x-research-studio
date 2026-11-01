"""Logical data model (blueprint section 12) as SQLAlchemy tables.

Implemented incrementally: every change here needs an Alembic migration, and
``tests/contracts/test_migrations.py`` fails when the two disagree.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from genesis_x_core.provenance import utcnow
from genesis_x_core.storage.db import Base

ID = String(32)


def _ts() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    owner: Mapped[str] = mapped_column(String(120))
    scope: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="active")
    created_at: Mapped[datetime] = _ts()


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    source: Mapped[str] = mapped_column(String(500))
    organism: Mapped[str | None] = mapped_column(String(120))
    tissue: Mapped[str | None] = mapped_column(String(120))
    assay: Mapped[str | None] = mapped_column(String(120))
    license: Mapped[str] = mapped_column(String(200))
    permitted_uses: Mapped[list[str]] = mapped_column(JSON, default=list)
    steward: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()
    versions: Mapped[list[DatasetVersion]] = relationship(back_populates="dataset", order_by="DatasetVersion.created_at")


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (UniqueConstraint("dataset_id", "version"),)
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True)
    version: Mapped[str] = mapped_column(String(80))
    uri: Mapped[str] = mapped_column(String(1000))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    data_schema: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    qc_status: Mapped[str] = mapped_column(String(40), default="not_run")
    qc_report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    lineage: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _ts()
    dataset: Mapped[Dataset] = relationship(back_populates="versions")


class Sample(Base):
    __tablename__ = "samples"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), index=True)
    source_sample_id: Mapped[str] = mapped_column(String(200))
    donor_id: Mapped[str | None] = mapped_column(String(200), index=True)
    tissue: Mapped[str | None] = mapped_column(String(120))
    grouping: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metadata_ref: Mapped[str | None] = mapped_column(String(500))


class Claim(Base):
    """A claim or hypothesis (ER diagram: HYPOTHESIS) with its evidence state."""

    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), index=True)
    statement: Mapped[str] = mapped_column(Text)
    claim_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40), default="proposed")
    maturity: Mapped[str] = mapped_column(String(4), default="E0")
    context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    method: Mapped[str | None] = mapped_column(Text)
    quality: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    alternatives: Mapped[list[str]] = mapped_column(JSON, default=list)
    uncertainty: Mapped[str | None] = mapped_column(Text)
    next_step: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    links: Mapped[list[EvidenceLink]] = relationship(back_populates="claim")


class EvidenceSource(Base):
    __tablename__ = "evidence_sources"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    source_type: Mapped[str] = mapped_column(String(40))
    citation: Mapped[str] = mapped_column(Text)
    uri: Mapped[str | None] = mapped_column(String(1000))
    dataset_version_id: Mapped[str | None] = mapped_column(ForeignKey("dataset_versions.id"))
    independence_group: Mapped[str] = mapped_column(String(200))
    context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    access_restrictions: Mapped[str | None] = mapped_column(String(200))
    source_date: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = _ts()


class EvidenceLink(Base):
    __tablename__ = "evidence_links"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.id"), index=True)
    relation: Mapped[str] = mapped_column(String(20))
    strength: Mapped[str] = mapped_column(String(20), default="moderate")
    limitations: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _ts()
    claim: Mapped[Claim] = relationship(back_populates="links")
    source: Mapped[EvidenceSource] = relationship()


class Target(Base):
    __tablename__ = "targets"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    identifier: Mapped[str] = mapped_column(String(120), unique=True)
    symbol: Mapped[str | None] = mapped_column(String(80))
    species: Mapped[str] = mapped_column(String(120))
    annotations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class TargetEvidence(Base):
    __tablename__ = "target_evidence"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    target_id: Mapped[str] = mapped_column(ForeignKey("targets.id"), index=True)
    claim_id: Mapped[str | None] = mapped_column(ForeignKey("claims.id"))
    dimension: Mapped[str] = mapped_column(String(60))
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class Compound(Base):
    __tablename__ = "compounds"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    canonical_identifier: Mapped[str] = mapped_column(String(200), unique=True)
    structure: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    properties: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class CompoundTarget(Base):
    __tablename__ = "compound_targets"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    compound_id: Mapped[str] = mapped_column(ForeignKey("compounds.id"), index=True)
    target_id: Mapped[str] = mapped_column(ForeignKey("targets.id"), index=True)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    assay: Mapped[str | None] = mapped_column(String(200))
    interaction_status: Mapped[str] = mapped_column(String(40), default="predicted")


class Experiment(Base):
    __tablename__ = "experiments"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(300))
    protocol_version: Mapped[str | None] = mapped_column(String(80))
    design: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    controls: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    approval_id: Mapped[str | None] = mapped_column(ForeignKey("approvals.id"))
    status: Mapped[str] = mapped_column(String(40), default="draft")
    kind: Mapped[str] = mapped_column(String(40), default="experiment", server_default="experiment")
    created_at: Mapped[datetime] = _ts()


class Observation(Base):
    __tablename__ = "observations"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    experiment_id: Mapped[str] = mapped_column(ForeignKey("experiments.id"), index=True)
    measurement: Mapped[str] = mapped_column(String(200))
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(40))
    quality_status: Mapped[str] = mapped_column(String(40), default="unchecked")
    conditions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    replicate: Mapped[int | None] = mapped_column(Integer)
    recorded_by: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[datetime] = _ts()


class Model(Base):
    __tablename__ = "models"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    module: Mapped[str] = mapped_column(String(80))
    task: Mapped[str] = mapped_column(String(120))
    intended_use: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _ts()
    versions: Mapped[list[ModelVersion]] = relationship(back_populates="model", order_by="ModelVersion.created_at")


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_id", "version"),)
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    model_id: Mapped[str] = mapped_column(ForeignKey("models.id"), index=True)
    version: Mapped[str] = mapped_column(String(80))
    lifecycle: Mapped[str] = mapped_column(String(40), default="registered")
    artifact_uri: Mapped[str] = mapped_column(String(1000))
    artifact_sha256: Mapped[str | None] = mapped_column(String(64))
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    training_data: Mapped[list[str]] = mapped_column(JSON, default=list)
    dependencies: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    inference_contract: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    validation: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = _ts()
    model: Mapped[Model] = relationship(back_populates="versions")


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"), index=True)
    protocol: Mapped[str] = mapped_column(Text)
    split_strategy: Mapped[str] = mapped_column(Text)
    leakage_controls: Mapped[list[str]] = mapped_column(JSON, default=list)
    baseline: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    independent: Mapped[bool] = mapped_column(Boolean, default=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    workflow_run_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_runs.id"))
    created_at: Mapped[datetime] = _ts()


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    workflow_id: Mapped[str] = mapped_column(String(120), index=True)
    workflow_version: Mapped[str] = mapped_column(String(40))
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"))
    state: Mapped[str] = mapped_column(String(40), index=True)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    requested_by: Mapped[str] = mapped_column(String(120))
    approval_id: Mapped[str | None] = mapped_column(ForeignKey("approvals.id"))
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _ts()
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    steps: Mapped[list[StepRun]] = relationship(back_populates="run", order_by="StepRun.position")


class StepRun(Base):
    __tablename__ = "step_runs"
    __table_args__ = (UniqueConstraint("run_id", "step_id"),)
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("workflow_runs.id"), index=True)
    step_id: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    output: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    log: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    run: Mapped[WorkflowRun] = relationship(back_populates="steps")


class Result(Base):
    __tablename__ = "results"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_runs.id"), index=True)
    model_version_id: Mapped[str | None] = mapped_column(ForeignKey("model_versions.id"))
    result_type: Mapped[str] = mapped_column(String(80))
    payload_uri: Mapped[str | None] = mapped_column(String(1000))
    payload_sha256: Mapped[str | None] = mapped_column(String(64))
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    lineage: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _ts()


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    subject_type: Mapped[str] = mapped_column(String(60))
    subject_id: Mapped[str] = mapped_column(String(32), index=True)
    reviewer: Mapped[str] = mapped_column(String(120))
    decision: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    action: Mapped[str] = mapped_column(String(120))
    subject_type: Mapped[str] = mapped_column(String(60))
    subject_id: Mapped[str] = mapped_column(String(32), index=True)
    scope: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    requested_by: Mapped[str] = mapped_column(String(120))
    approver: Mapped[str | None] = mapped_column(String(120))
    decision: Mapped[str] = mapped_column(String(20), default="pending")
    rationale: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _ts()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    """Tamper-evident audit log: each row hashes its content plus the previous hash."""

    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    actor: Mapped[str] = mapped_column(String(120))
    actor_role: Mapped[str] = mapped_column(String(40))
    operation: Mapped[str] = mapped_column(String(120))
    object_type: Mapped[str] = mapped_column(String(60))
    object_id: Mapped[str | None] = mapped_column(String(200))
    outcome: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = _ts()


class KnowledgeEdge(Base):
    __tablename__ = "knowledge_edges"
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    subject_type: Mapped[str] = mapped_column(String(60))
    subject_id: Mapped[str] = mapped_column(String(200), index=True)
    predicate: Mapped[str] = mapped_column(String(80))
    object_type: Mapped[str] = mapped_column(String(60))
    object_id: Mapped[str] = mapped_column(String(200), index=True)
    claim_id: Mapped[str | None] = mapped_column(ForeignKey("claims.id"))
    edge_status: Mapped[str] = mapped_column(String(40))
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _ts()


class ModuleRecord(Base):
    """Live module status registry, synced from ``modules/catalog.yaml``."""

    __tablename__ = "module_records"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(40))
    location: Mapped[str | None] = mapped_column(String(300))
    api_namespace: Mapped[str | None] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class IdentifierMapping(Base):
    __tablename__ = "identifier_mappings"
    __table_args__ = (UniqueConstraint("namespace", "source_id", "target_namespace"),)
    id: Mapped[str] = mapped_column(ID, primary_key=True)
    namespace: Mapped[str] = mapped_column(String(60))
    source_id: Mapped[str] = mapped_column(String(200))
    target_namespace: Mapped[str] = mapped_column(String(60))
    target_id: Mapped[str] = mapped_column(String(200))
    method: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = _ts()


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    principal: Mapped[str] = mapped_column(String(120), primary_key=True)
    endpoint: Mapped[str] = mapped_column(String(200))
    request_hash: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict[str, Any]] = mapped_column(JSON)
    status_code: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _ts()
