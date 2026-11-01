"""/api/v1/knowledge-graph: the reference graph (Hetionet and ontologies) and the Discovery Lineage Graph (Domain K).

The claim-backed edge endpoints (``/knowledge-graph/edges``, ``/neighbors``) live with the evidence router.
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.dependencies import PrincipalDep, UowDep
from genesis_x_core.errors import NotFoundError, ReadinessError
from genesis_x_knowledge_graph import lineage
from modules.domain_11_knowledge_graph.workflows import LIMITATIONS, open_graph
from genesis_x_knowledge_graph.reference_graph import BULK_METAEDGES, METAEDGES
from genesis_x_governance.permissions import require

router = APIRouter(prefix="/knowledge-graph", tags=["knowledge-graph"])
HINT = "No reference graph yet. Register Hetionet (genesis-x data fetch --only hetionet,hetionet_nodes --register), then run genesis-x run knowledge.build_reference_graph."


def _graph(session):
    opened = open_graph(session)
    if opened is None:
        raise ReadinessError(HINT)
    return opened


@router.get("/reference/status")
def status(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        opened = open_graph(session)
        if opened is None:
            return {"available": False, "message": HINT}
        graph, row = opened
        meta = graph.meta()
        return {"available": True, "result_id": row.id, "run_id": row.run_id, "uri": row.payload_uri, "sha256": row.payload_sha256, "built_at": meta.get("built_at"),
                "counts": meta.get("counts"), "skipped": meta.get("skipped"), "sources": meta.get("provenance"), "kinds": graph.kinds(),
                "metaedges": {k: {"source": v[0], "verb": v[1], "target": v[2], "bulk": k in BULK_METAEDGES} for k, v in METAEDGES.items()}, "limitations": LIMITATIONS}


@router.get("/reference/search")
def search(principal: PrincipalDep, uow: UowDep, q: str = Query(min_length=1, max_length=120), kind: str | None = None, limit: int = Query(20, ge=1, le=100)) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        graph, _ = _graph(session)
        return {"items": graph.search(q, kind, limit)}


@router.get("/reference/nodes/{node_id:path}")
def node(node_id: str, principal: PrincipalDep, uow: UowDep, limit: int = Query(60, ge=1, le=500)) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        graph, _ = _graph(session)
        found = graph.node(node_id)
        if found is None:
            raise NotFoundError(f"No node '{node_id}' in the reference graph.")
        return found | {"degree": graph.degree(node_id), "neighbors": graph.neighbors(node_id, limit=limit)}


@router.get("/reference/paths")
def paths(principal: PrincipalDep, uow: UowDep, source: str, target: str, max_length: int = Query(3, ge=1, le=4), include_bulk: bool = False) -> dict:
    """Shortest paths between two nodes. Expression and GO-membership edges are skipped unless include_bulk is set."""
    require(principal, "evidence.read")
    with uow() as session:
        graph, _ = _graph(session)
        for n in (source, target):
            if graph.node(n) is None:
                raise NotFoundError(f"No node '{n}' in the reference graph.")
        found = graph.paths(source, target, max_length=max_length, include_bulk=include_bulk)
    return {"source": source, "target": target, "paths": found, "limitations": LIMITATIONS}


@router.get("/agex")
def agex(principal: PrincipalDep, uow: UowDep) -> dict:
    """AGE-X's every-fold genes, mapped to their human orthologs, and what Hetionet connects them to."""
    from modules.domain_03_omni_genome_x.service import open_index, stability_genes

    require(principal, "evidence.read")
    with uow() as session:
        graph, row = _graph(session)
        stable = stability_genes(session)
        index = open_index(session)
        if stable is None or index is None:
            return {"available": False, "message": "Needs the AGE-X gene-stability run and the genome reference index."}
        mapping = []
        seeds = []
        for g in stable["genes"]:
            human = [o for o in index[0].orthologs(g["symbol"], "mouse") if o.get("entrez")]
            nodes = graph.genes_by_entrez([o["entrez"] for o in human])
            mapping.append({"mouse": g["symbol"], "human": [o["symbol"] for o in human], "nodes": [n["id"] for n in nodes.values()]})
            seeds.extend(n["id"] for n in nodes.values())
        sub = graph.neighbourhood(sorted(set(seeds)))
    return {"available": True, "graph_result_id": row.id, "stability_run_id": stable["run_id"], "mapping": mapping, **sub, "limitations": LIMITATIONS}


@router.get("/lineage")
def lineage_graph(principal: PrincipalDep, uow: UowDep) -> dict:
    """Every dataset version, run, result, model version, evidence source and claim, with how each came from the others."""
    require(principal, "evidence.read")
    with uow() as session:
        return lineage.build(session)


@router.get("/lineage/{object_id}")
def lineage_trace(object_id: str, principal: PrincipalDep, uow: UowDep, direction: str = Query("both", pattern="^(both|up|down)$")) -> dict:
    require(principal, "evidence.read")
    with uow() as session:
        graph = lineage.build(session)
    traced = lineage.trace(graph, object_id, direction=direction)
    if traced["object"] is None:
        raise NotFoundError(f"No platform object '{object_id}' in the lineage graph.")
    return traced
