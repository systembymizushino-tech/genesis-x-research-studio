"""Versioned request bodies for the v1 API."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.contracts import ClaimStatus, ClaimType, EvidenceMaturity, EvidenceRelation, EvidenceType, ModelLifecycle
from genesis_x_core.entities import ScientificContext


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DatasetCreate(Body):
    name: str = Field(min_length=3, max_length=200)
    source: str = Field(min_length=3, description="Origin, e.g. 'Tabula Muris Senis (CELLxGENE Census)'.")
    organism: str | None = None
    tissue: str | None = None
    assay: str | None = None
    license: str = Field(min_length=2, description="License or 'unknown' if not yet established.")
    permitted_uses: list[str] = Field(default_factory=lambda: ["research"])
    steward: str | None = None
    description: str | None = None


class DatasetVersionCreate(Body):
    version: str = Field(min_length=1, max_length=80)
    path: str = Field(description="Server-side file path inside GENESIS_DATA_ROOT, or a portable URI (data://...).")
    data_schema: dict[str, Any] = Field(default_factory=dict)
    lineage: dict[str, Any] = Field(default_factory=dict)


class QCRequest(Body):
    label_column: str = "development_stage"
    group_column: str = "donor_id"
    gene_column: str = "feature_name"
    cell_type_column: str = "cell_type"


class ModelCreate(Body):
    name: str = Field(min_length=3)
    module: str
    task: str
    intended_use: str = Field(min_length=10)


class ModelVersionCreate(Body):
    version: str
    artifact_path: str = Field(description="Server-side path inside GENESIS_ARTIFACTS_ROOT.")
    configuration: dict[str, Any] = Field(default_factory=dict)
    training_data: list[str] = Field(default_factory=list)
    inference_contract: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class EvaluationCreate(Body):
    protocol: str
    split_strategy: str
    leakage_controls: list[str] = Field(min_length=1)
    baseline: dict[str, Any]
    metrics: dict[str, Any] = Field(default_factory=dict)
    independent: bool = False
    limitations: list[str] = Field(default_factory=list)


class LifecycleTransition(Body):
    target: ModelLifecycle
    rationale: str = Field(min_length=10)
    validation: dict[str, Any] | None = None


class ClaimCreate(Body):
    statement: str = Field(min_length=10)
    claim_type: ClaimType
    project_id: str | None = None
    context: ScientificContext = Field(default_factory=ScientificContext)
    method: str | None = None
    alternatives: list[str] = Field(default_factory=list)
    uncertainty: str | None = None
    next_step: str | None = None


class SourceCreate(Body):
    source_type: EvidenceType
    citation: str = Field(min_length=3)
    independence_group: str = Field(min_length=1, description="Same lab/cohort/dataset = same group; drives the independence rules.")
    uri: str | None = None
    dataset_version_id: str | None = None
    context: ScientificContext = Field(default_factory=ScientificContext)
    access_restrictions: str | None = None
    source_date: str | None = None


class LinkCreate(Body):
    source_id: str
    relation: EvidenceRelation
    strength: Literal["weak", "moderate", "strong"] = "moderate"
    limitations: str | None = None


class Promotion(Body):
    target: EvidenceMaturity
    rationale: str = Field(min_length=10)


class StatusChange(Body):
    status: ClaimStatus
    rationale: str = Field(min_length=10)


class EdgeCreate(Body):
    subject_type: str
    subject_id: str
    predicate: str
    object_type: str
    object_id: str
    claim_id: str | None = None


class RunSubmit(Body):
    workflow_id: str
    inputs: dict[str, Any] = Field(default_factory=dict)
    parameters: dict[str, Any] = Field(default_factory=dict)
    project_id: str | None = None


class ApprovalDecisionBody(Body):
    approve: bool
    rationale: str = Field(min_length=10)


class AgingPredictionRequest(Body):
    expression_scale: Literal["log1p_cpm"] = "log1p_cpm"
    expression: dict[str, float] = Field(min_length=1, description="Gene -> log1p(CPM) for every selected gene of the model.")
    model_version_id: str | None = None
    purpose: Literal["research", "production"] = "research"


class ExperimentCreate(Body):
    title: str = Field(min_length=3)
    project_id: str | None = None
    protocol_version: str | None = None
    design: dict[str, Any] = Field(default_factory=dict)
    controls: dict[str, Any] = Field(default_factory=dict)
