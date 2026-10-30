"""Identifier harmonization.

Source identifiers are always retained alongside any mapped identifier and the
method used, so a mapping can be audited or redone.
"""
from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import ReadinessError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import IdentifierMapping

KNOWN_NAMESPACES = {"ensembl_gene", "ncbi_gene", "uniprot", "gene_symbol", "cell_ontology", "uberon", "inchikey", "chebi", "source"}


def normalize_gene_names(names: Sequence[object]) -> list[str]:
    """Stable non-empty feature names; duplicates are an error, never silently merged."""
    result = [str(x).strip() for x in names]
    if any(not x or x.lower() in {"nan", "none"} for x in result):
        raise ReadinessError("Gene identifiers contain missing or empty values.")
    if len(set(result)) != len(result):
        seen: set[str] = set()
        dupes = sorted({x for x in result if x in seen or seen.add(x)})
        raise ReadinessError(
            "Gene identifiers are not unique. Resolve duplicates explicitly (e.g. switch to Ensembl IDs) before analysis.",
            details={"n_duplicates": len(result) - len(set(result)), "examples": dupes[:10]},
        )
    return result


def record_mapping(session: Session, *, namespace: str, source_id: str, target_namespace: str, target_id: str, method: str) -> IdentifierMapping:
    for ns in (namespace, target_namespace):
        if ns not in KNOWN_NAMESPACES:
            raise ReadinessError(f"Unknown identifier namespace '{ns}'.", details={"known": sorted(KNOWN_NAMESPACES)})
    existing = session.execute(
        select(IdentifierMapping).where(
            IdentifierMapping.namespace == namespace, IdentifierMapping.source_id == source_id, IdentifierMapping.target_namespace == target_namespace
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    mapping = IdentifierMapping(id=new_id("identifier_mapping"), namespace=namespace, source_id=source_id, target_namespace=target_namespace, target_id=target_id, method=method)
    session.add(mapping)
    session.flush()
    return mapping
