"""Cross-domain knowledge graph on relational tables.

Mechanistic edges (``regulates``, ``binds``, ...) must cite a claim, and their
status is that claim's type and maturity: a predicted interaction stays a
prediction in the graph until its claim matures. Reference annotations
(orthology, membership, expression context) may be recorded without a claim.
A dedicated graph database is deferred until query patterns justify it.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from genesis_x_core.contracts import EvidenceMaturity
from genesis_x_core.errors import ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Claim, KnowledgeEdge
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require

NODE_TYPES = {"gene", "transcript", "protein", "variant", "cell_type", "tissue", "pathway", "phenotype", "target", "compound", "publication", "dataset", "experiment", "disease", "biomarker"}
MECHANISTIC = {"regulates", "activates", "inhibits", "binds", "causes", "modulates", "interacts_with", "associated_with"}
REFERENCE = {"has_ortholog", "member_of", "expressed_in", "annotated_with", "encodes", "located_in", "measured_in"}


def add_edge(session: Session, principal: Principal, data: dict[str, Any]) -> KnowledgeEdge:
    require(principal, "graph.write")
    predicate = data["predicate"]
    for side in ("subject_type", "object_type"):
        if data[side] not in NODE_TYPES:
            raise ValidationFailedError(f"Unknown node type '{data[side]}'.", details={"allowed": sorted(NODE_TYPES)})
    if predicate not in MECHANISTIC | REFERENCE:
        raise ValidationFailedError(f"Unknown predicate '{predicate}'.", details={"mechanistic": sorted(MECHANISTIC), "reference": sorted(REFERENCE)})
    claim_id = data.get("claim_id")
    if predicate in MECHANISTIC:
        if not claim_id:
            raise ValidationFailedError(f"Mechanistic predicate '{predicate}' must cite a claim (claim_id).")
        claim = session.get(Claim, claim_id)
        if claim is None:
            raise ValidationFailedError(f"Claim {claim_id} not found.")
        status = f"{claim.claim_type}@{claim.maturity}"
    else:
        status = "reference_annotation"
    edge = KnowledgeEdge(
        id=new_id("edge"),
        subject_type=data["subject_type"],
        subject_id=data["subject_id"],
        predicate=predicate,
        object_type=data["object_type"],
        object_id=data["object_id"],
        claim_id=claim_id,
        edge_status=status,
        created_by=principal.name,
    )
    session.add(edge)
    session.flush()
    record_event(session, principal, "graph.edge.create", "knowledge_edge", edge.id, details={"predicate": predicate})
    return edge


def current_status(session: Session, edge: KnowledgeEdge) -> str:
    """Edge status is derived live from its claim, so promotions propagate."""
    if not edge.claim_id:
        return edge.edge_status
    claim = session.get(Claim, edge.claim_id)
    return f"{claim.claim_type}@{claim.maturity}" if claim else "claim_missing"


def neighbors(session: Session, node_type: str, node_id: str, *, min_maturity: str | None = None) -> list[dict[str, Any]]:
    stmt = select(KnowledgeEdge).where(
        or_(
            (KnowledgeEdge.subject_type == node_type) & (KnowledgeEdge.subject_id == node_id),
            (KnowledgeEdge.object_type == node_type) & (KnowledgeEdge.object_id == node_id),
        )
    )
    floor = EvidenceMaturity(min_maturity).rank if min_maturity else None
    out = []
    for edge in session.execute(stmt).scalars():
        status = current_status(session, edge)
        if floor is not None and edge.claim_id:
            maturity = status.rsplit("@", 1)[-1]
            if maturity.startswith("E") and EvidenceMaturity(maturity).rank < floor:
                continue
        out.append(
            {
                "id": edge.id,
                "subject": {"type": edge.subject_type, "id": edge.subject_id},
                "predicate": edge.predicate,
                "object": {"type": edge.object_type, "id": edge.object_id},
                "claim_id": edge.claim_id,
                "status": status,
            }
        )
    return out
