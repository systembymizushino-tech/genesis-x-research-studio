"""Shared vocabularies and the base class for versioned contracts.

These enumerations are the platform's controlled vocabulary. Adding a value is
a backwards-compatible change; renaming or removing one requires a schema
version bump and a migration.
"""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = "1.0"


class ModuleStatus(StrEnum):
    EXISTING_VERIFIED = "existing_verified"
    EXISTING_UNVERIFIED = "existing_unverified"
    PARTIALLY_IMPLEMENTED = "partially_implemented"
    PLANNED = "planned"
    EXPERIMENTAL = "experimental"
    VALIDATED_FOR_SCOPE = "validated_for_scope"
    RETIRED = "retired"


class EvidenceMaturity(StrEnum):
    """Internal organisational stages (blueprint section 6), not a regulatory grade."""

    E0 = "E0"  # proposed
    E1 = "E1"  # computationally supported
    E2 = "E2"  # independently corroborated
    E3 = "E3"  # experimentally supported
    E4 = "E4"  # replicated and contextually validated
    E5 = "E5"  # translation-specific evidence

    @property
    def rank(self) -> int:
        return int(self.value[1])


class ClaimType(StrEnum):
    OBSERVATION = "observation"
    ASSOCIATION = "association"
    CAUSAL_INFERENCE = "causal_inference"
    PREDICTION = "prediction"
    HYPOTHESIS = "hypothesis"
    EXPERIMENTALLY_VALIDATED = "experimentally_validated"


class ClaimStatus(StrEnum):
    PROPOSED = "proposed"
    UNDER_REVIEW = "under_review"
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    REPLICATED = "replicated"
    RETIRED = "retired"


class EvidenceType(StrEnum):
    PUBLICATION = "publication"
    DATASET = "dataset"
    ANALYSIS = "analysis"
    MODEL_OUTPUT = "model_output"
    EXPERIMENTAL_OBSERVATION = "experimental_observation"
    CLINICAL = "clinical"
    EXPERT_REVIEW = "expert_review"


class EvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXTUALIZES = "contextualizes"


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REQUIRES_APPROVAL = "requires_approval"


TERMINAL_JOB_STATES = frozenset({JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED})


class ModelLifecycle(StrEnum):
    REGISTERED = "registered"
    REPRODUCED = "reproduced"
    EVALUATED = "evaluated"
    REVIEWED = "reviewed"
    APPROVED_FOR_USE = "approved_for_use"
    MONITORED = "monitored"
    RETIRED = "retired"
    SUPERSEDED = "superseded"


class ValidationStatus(StrEnum):
    EXPLORATORY = "exploratory"
    INTERNALLY_VALIDATED = "internally_validated"
    INDEPENDENTLY_VALIDATED = "independently_validated"
    VALIDATED_FOR_SCOPE = "validated_for_scope"


class QCStatus(StrEnum):
    NOT_RUN = "not_run"
    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    FAILED = "failed"


class ApprovalDecision(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Role(StrEnum):
    RESEARCHER = "researcher"
    REVIEWER = "reviewer"
    ADMIN = "admin"
    SERVICE = "service"
    AGENT = "agent"


class GenesisContract(BaseModel):
    """Base class for every versioned, externally visible contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    schema_version: str = SCHEMA_VERSION
