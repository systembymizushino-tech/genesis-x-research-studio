"""Data schemas for OMNI-GENOME-X results. The reference index itself is a SQLite file; its summary is validated."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.result_schema import ResultSchema


class EnrichedSet(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    name: str
    collection: str
    overlap: int = Field(ge=0)
    set_size: int = Field(ge=0)
    p_value: float = Field(ge=0, le=1)
    q_value: float = Field(ge=0, le=1)
    genes: list[str]


class Collection(BaseModel):
    model_config = ConfigDict(extra="allow")
    collection: str
    sets_tested: int
    results: list[EnrichedSet]


class EnrichmentReport(ResultSchema):
    """``enrichment.json`` from ``genomics.enrichment`` (hypergeometric test, Benjamini-Hochberg across sets tested)."""
    source_run_id: str
    hits: list[str]
    universe_size: int
    n_folds: int
    collections: list[Collection]
    limitations: list[str]


class PseudobulkDE(ResultSchema):
    """``de-report.json`` from ``genomics.pseudobulk_de``: one entry per tissue x cell-type context tested."""
    status: Literal["completed_pseudobulk_de"]
    baseline_stage: str
    contrast_stage: str
    fdr: float = Field(gt=0, lt=1)
    contexts: list[dict[str, Any]]
    skipped: list[dict[str, Any]]
    limitations: list[str] = Field(min_length=1)


class NetworkGenetics(ResultSchema):
    """``network-genetics.json`` from ``genomics.network_genetics``."""
    status: Literal["completed_network_genetics"]
    de_run: str
    contexts: list[dict[str, Any]]
    genetics: dict[str, Any]
    sources: dict[str, Any]
    limitations: list[str] = Field(min_length=1)


RESULT_SCHEMAS = {"genomics_enrichment": EnrichmentReport, "genomics_pseudobulk_de": PseudobulkDE, "genomics_network_genetics": NetworkGenetics}
