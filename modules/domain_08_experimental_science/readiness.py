"""Experiment specification and fail-closed readiness gate.

A simulation is never run, and no prediction is fabricated, unless every gate
passes and a compatible, validated model exists. Observational aging data
alone cannot identify intervention effects.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ResearchQuestion(BaseModel):
    area: str = Field(min_length=2)
    question: str = Field(min_length=10)


class BiologicalContext(BaseModel):
    species: str = Field(min_length=2)
    tissue: str = Field(min_length=2)
    cell_type: str | None = None
    age_group: str | None = None
    senescence_definition: str | None = None


class ExperimentDesign(BaseModel):
    intervention: dict[str, Any] | str | None = None
    control: dict[str, Any] | str | None = None
    primary_endpoint: str = Field(min_length=2)
    expression_scale: str | None = None
    comparison: str = "intervention_vs_control"


class ModelPolicy(BaseModel):
    selection: str = "best_validated_compatible_model"
    model_version_id: str | None = None
    independent_validation_required: bool = True
    uncertainty_assessment_required: bool = True


class ExperimentData(BaseModel):
    dataset_version_id: str | None = None
    reference_genome: str | None = None
    quality_control_verified: bool = False


class ExperimentSpec(BaseModel):
    experiment_id: str = Field(min_length=3)
    schema_version: str = "1.0"
    status: Literal["draft", "validated", "queued"] = "draft"
    research_question: ResearchQuestion
    biological_context: BiologicalContext
    data: ExperimentData = Field(default_factory=ExperimentData)
    design: ExperimentDesign
    model_policy: ModelPolicy = Field(default_factory=ModelPolicy)


class ReadinessReport(BaseModel):
    experiment_id: str
    ready: bool
    blockers: list[str]
    warnings: list[str]
    perturbation_model_available: bool = False


class SimulationResponse(BaseModel):
    experiment_id: str
    status: Literal["blocked", "no_eligible_model", "completed", "failed"]
    predictions: list[dict[str, Any]]
    message: str
    blockers: list[str]


def assess_readiness(spec: ExperimentSpec, *, dataset_qc_status: str | None = None, perturbation_model_available: bool = False) -> ReadinessReport:
    blockers: list[str] = []
    warnings: list[str] = []
    if not spec.design.intervention:
        blockers.append("intervention_not_specified")
    if not spec.design.control:
        blockers.append("control_not_specified")
    if not spec.biological_context.cell_type:
        blockers.append("target_cell_population_not_specified")
    if not spec.data.dataset_version_id:
        blockers.append("registered_dataset_version_required")
    elif dataset_qc_status not in ("passed", "passed_with_warnings"):
        blockers.append("dataset_quality_control_not_passed")
    if not spec.data.reference_genome:
        blockers.append("reference_genome_not_verified")
    if not perturbation_model_available:
        blockers.append("no_validated_perturbation_model_registered")
    warnings.append("observational aging data alone cannot identify intervention effects")
    warnings.append("gene-expression changes alone do not demonstrate functional rejuvenation")
    return ReadinessReport(experiment_id=spec.experiment_id, ready=not blockers, blockers=blockers, warnings=warnings, perturbation_model_available=perturbation_model_available)


def simulate(spec: ExperimentSpec, readiness: ReadinessReport) -> SimulationResponse:
    if not readiness.ready:
        return SimulationResponse(experiment_id=spec.experiment_id, status="blocked", predictions=[], message="Simulation blocked: required evidence and eligibility gates have not passed.", blockers=readiness.blockers)
    return SimulationResponse(experiment_id=spec.experiment_id, status="no_eligible_model", predictions=[], message="No compatible, independently validated perturbation model is registered. No prediction was generated.",
                              blockers=["simulation_runner_not_configured"])
