"""Claims, sources and evidence links, with promotion rules enforced in one place."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.contracts import ClaimStatus, ClaimType, EvidenceMaturity, EvidenceRelation, EvidenceType
from genesis_x_core.errors import NotFoundError, PermissionDeniedError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Claim, EvidenceLink, EvidenceSource, Review
from genesis_x_evidence.maturity import LinkedEvidence, MaturityAssessment, assess
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, has_permission, require

HIGH_STATUSES = {ClaimStatus.SUPPORTED, ClaimStatus.REPLICATED}


def create_claim(session: Session, principal: Principal, data: dict[str, Any]) -> Claim:
    require(principal, "evidence.create")
    claim_type = ClaimType(data["claim_type"])
    if claim_type == ClaimType.EXPERIMENTALLY_VALIDATED:
        raise ValidationFailedError(
            "A claim cannot be created as experimentally validated; create it as a hypothesis or observation and link experimental evidence."
        )
    claim = Claim(
        id=new_id("claim"),
        project_id=data.get("project_id"),
        statement=data["statement"],
        claim_type=claim_type,
        status=ClaimStatus.PROPOSED,
        maturity=EvidenceMaturity.E0,
        context=data.get("context") or {},
        method=data.get("method"),
        quality=data.get("quality") or {},
        alternatives=data.get("alternatives") or [],
        uncertainty=data.get("uncertainty"),
        next_step=data.get("next_step"),
        provenance=(data.get("provenance") or {}) | {"created_by_role": str(principal.role)},
        created_by=principal.name,
    )
    session.add(claim)
    session.flush()
    record_event(session, principal, "evidence.claim.create", "claim", claim.id, details={"claim_type": str(claim_type)})
    return claim


def add_source(session: Session, principal: Principal, data: dict[str, Any]) -> EvidenceSource:
    require(principal, "evidence.create")
    source = EvidenceSource(
        id=new_id("evidence_source"),
        source_type=EvidenceType(data["source_type"]),
        citation=data["citation"],
        uri=data.get("uri"),
        dataset_version_id=data.get("dataset_version_id"),
        independence_group=data["independence_group"],
        context=data.get("context") or {},
        access_restrictions=data.get("access_restrictions"),
        source_date=data.get("source_date"),
    )
    session.add(source)
    session.flush()
    record_event(session, principal, "evidence.source.create", "evidence_source", source.id)
    return source


def link_evidence(session: Session, principal: Principal, claim_id: str, data: dict[str, Any]) -> EvidenceLink:
    require(principal, "evidence.create")
    claim = get_claim(session, claim_id)
    source = session.get(EvidenceSource, data["source_id"])
    if source is None:
        raise NotFoundError(f"Evidence source {data['source_id']} not found.")
    link = EvidenceLink(
        id=new_id("evidence_link"),
        claim_id=claim.id,
        source_id=source.id,
        relation=EvidenceRelation(data["relation"]),
        strength=data.get("strength", "moderate"),
        limitations=data.get("limitations"),
        created_by=principal.name,
    )
    session.add(link)
    session.flush()
    session.refresh(claim)
    record_event(session, principal, "evidence.link.create", "claim", claim.id, details={"source_id": source.id, "relation": str(link.relation)})
    return link


def get_claim(session: Session, claim_id: str) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim {claim_id} not found.")
    return claim


def list_claims(session: Session, *, min_maturity: str | None = None, status: str | None = None, limit: int = 100) -> list[Claim]:
    stmt = select(Claim).order_by(Claim.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Claim.status == status)
    claims = list(session.execute(stmt).scalars())
    if min_maturity:
        floor = EvidenceMaturity(min_maturity).rank
        claims = [c for c in claims if EvidenceMaturity(c.maturity).rank >= floor]
    return claims


def assess_claim(session: Session, claim: Claim, *, translational_review_approved: bool = False) -> MaturityAssessment:
    evidence = [
        LinkedEvidence(EvidenceType(link.source.source_type), EvidenceRelation(link.relation), link.source.independence_group)
        for link in claim.links
    ]
    return assess(evidence, translational_review_approved=translational_review_approved)


def _translational_review_approved(session: Session, claim_id: str) -> bool:
    review = session.execute(
        select(Review).where(Review.subject_type == "claim", Review.subject_id == claim_id, Review.decision == "translational_approved")
    ).first()
    return review is not None


def promote(session: Session, principal: Principal, claim_id: str, target: str, rationale: str) -> Claim:
    """Raise a claim's maturity. Never above what its evidence supports."""
    claim = get_claim(session, claim_id)
    target_level = EvidenceMaturity(target)
    if principal.is_agent:
        raise PermissionDeniedError("Research agents cannot promote evidence maturity; a human researcher or reviewer must.")
    require(principal, "evidence.promote")
    if target_level.rank >= 2 and not has_permission(principal, "evidence.promote_high"):
        raise PermissionDeniedError("Promotion to E2 or above requires a reviewer.")
    if target_level.rank <= EvidenceMaturity(claim.maturity).rank:
        raise ValidationFailedError(f"Claim is already at {claim.maturity}; promotion must increase maturity.")
    assessment = assess_claim(session, claim, translational_review_approved=_translational_review_approved(session, claim.id))
    if target_level.rank > assessment.max_supported.rank:
        raise ValidationFailedError(
            f"Linked evidence supports at most {assessment.max_supported}; cannot promote to {target_level}.",
            details={"unmet": assessment.unmet_for_next, "warnings": assessment.warnings},
        )
    if not rationale or len(rationale.strip()) < 10:
        raise ValidationFailedError("Promotion needs a rationale of at least 10 characters.")
    previous = claim.maturity
    claim.maturity = target_level
    if claim.status == ClaimStatus.PROPOSED:
        claim.status = ClaimStatus.UNDER_REVIEW
    session.add(Review(id=new_id("review"), subject_type="claim", subject_id=claim.id, reviewer=principal.name, decision=f"promote:{previous}->{target_level}", rationale=rationale.strip()))
    session.flush()
    record_event(session, principal, "evidence.claim.promote", "claim", claim.id, details={"from": str(previous), "to": str(target_level)})
    return claim


def set_status(session: Session, principal: Principal, claim_id: str, status: str, rationale: str) -> Claim:
    claim = get_claim(session, claim_id)
    new_status = ClaimStatus(status)
    if principal.is_agent:
        raise PermissionDeniedError("Research agents cannot change claim status.")
    if new_status in HIGH_STATUSES:
        require(principal, "evidence.promote_high")
    else:
        require(principal, "evidence.promote")
    if new_status == ClaimStatus.REPLICATED and EvidenceMaturity(claim.maturity).rank < 4:
        raise ValidationFailedError("Status 'replicated' requires maturity E4.")
    if new_status == ClaimStatus.SUPPORTED and EvidenceMaturity(claim.maturity).rank < 1:
        raise ValidationFailedError("Status 'supported' requires at least E1.")
    previous = claim.status
    claim.status = new_status
    session.add(Review(id=new_id("review"), subject_type="claim", subject_id=claim.id, reviewer=principal.name, decision=f"status:{previous}->{new_status}", rationale=rationale))
    session.flush()
    record_event(session, principal, "evidence.claim.status", "claim", claim.id, details={"from": str(previous), "to": str(new_status)})
    return claim


def attach_analysis(
    session: Session,
    principal: Principal,
    *,
    claim_id: str | None,
    claim: dict[str, Any],
    source: dict[str, Any],
    relation: str,
    strength: str = "moderate",
    limitations: str | None = None,
) -> tuple[Claim, bool]:
    """Link one analysis result to a claim as evidence, creating the claim (E0, proposed) if needed.

    Repeating the call does not duplicate anything: an existing claim with the same statement is
    reused, and a source with the same citation already linked to the claim is left as it is.
    Returns the claim and whether a new link was made.
    """
    if claim_id:
        target = get_claim(session, claim_id)
    else:
        target = session.execute(select(Claim).where(Claim.statement == claim["statement"]).order_by(Claim.created_at)).scalars().first()
        if target is None:
            target = create_claim(session, principal, claim)
    for link in target.links:
        if link.source.citation == source["citation"]:
            return target, False
    created = add_source(session, principal, source)
    link_evidence(session, principal, target.id, {"source_id": created.id, "relation": relation, "strength": strength, "limitations": limitations})
    return target, True
