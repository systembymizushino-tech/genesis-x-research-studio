"""Evidence maturity rules (E0-E5).

Pure functions: given the evidence linked to a claim, return the highest stage
that evidence can support and what is missing for the next one. A claim's
stored maturity can never exceed this, whoever asks.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from genesis_x_core.contracts import EvidenceMaturity, EvidenceRelation, EvidenceType

COMPUTATIONAL = {EvidenceType.ANALYSIS, EvidenceType.MODEL_OUTPUT, EvidenceType.DATASET, EvidenceType.PUBLICATION, EvidenceType.EXPERT_REVIEW}


@dataclass(frozen=True)
class LinkedEvidence:
    source_type: EvidenceType
    relation: EvidenceRelation
    independence_group: str


@dataclass
class MaturityAssessment:
    max_supported: EvidenceMaturity
    unmet_for_next: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    supporting_groups: int = 0
    contradicting_groups: int = 0


def assess(evidence: list[LinkedEvidence], *, translational_review_approved: bool = False) -> MaturityAssessment:
    supporting = [e for e in evidence if e.relation == EvidenceRelation.SUPPORTS]
    contradicting = [e for e in evidence if e.relation == EvidenceRelation.CONTRADICTS]
    support_groups = {e.independence_group for e in supporting}
    experimental_groups = {e.independence_group for e in supporting if e.source_type == EvidenceType.EXPERIMENTAL_OBSERVATION}
    has_clinical = any(e.source_type == EvidenceType.CLINICAL for e in supporting)

    checks: list[tuple[EvidenceMaturity, bool, str]] = [
        (EvidenceMaturity.E1, bool(supporting), "at least one supporting analysis, model output, dataset or publication"),
        (EvidenceMaturity.E2, len(support_groups) >= 2, "supporting evidence from at least two independent sources (different independence groups)"),
        (EvidenceMaturity.E3, len(experimental_groups) >= 1, "at least one supporting experimental observation"),
        (EvidenceMaturity.E4, len(experimental_groups) >= 2, "experimental support replicated in at least two independent contexts"),
        (EvidenceMaturity.E5, has_clinical and translational_review_approved, "translation-specific (clinical) evidence plus an approved translational review"),
    ]
    level = EvidenceMaturity.E0
    unmet: list[str] = []
    for stage, satisfied, requirement in checks:
        if satisfied:
            level = stage
            continue
        unmet.append(f"{stage}: {requirement}")
        break  # stages are cumulative; stop at the first unmet stage

    warnings: list[str] = []
    contra_groups = {e.independence_group for e in contradicting}
    if contra_groups:
        warnings.append(f"{len(contra_groups)} independent source group(s) contradict this claim; reconcile before promotion.")
    if contra_groups and len(contra_groups) >= len(support_groups):
        warnings.append("Contradicting evidence is at least as broad as supporting evidence; consider status 'contradicted'.")
    return MaturityAssessment(level, unmet, warnings, len(support_groups), len(contra_groups))
