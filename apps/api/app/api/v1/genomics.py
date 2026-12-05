"""/api/v1/genomics: OMNI-GENOME-X reference index, gene lookup, ageing genes and enrichment."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import Field

from app.dependencies import PrincipalDep, UowDep
from app.schemas.requests import Body
from genesis_x_core.errors import NotFoundError, ReadinessError
from genesis_x_governance.permissions import require
from modules.domain_03_omni_genome_x import LIMITATIONS
from modules.domain_03_omni_genome_x.enrichment import enrich
from modules.domain_03_omni_genome_x.service import latest_enrichment, open_index, stability_genes

router = APIRouter(prefix="/genomics", tags=["genomics"])
Species = Literal["mouse", "human"]
BUILD_HINT = "No genome reference index yet. Run the genomics.build_reference_index workflow (genesis-x run genomics.build_reference_index)."


def _index(session):
    opened = open_index(session)
    if opened is None:
        raise ReadinessError(BUILD_HINT)
    return opened


@router.get("/status")
def status(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        opened = open_index(session)
        if opened is None:
            return {"available": False, "message": BUILD_HINT}
        index, result = opened
        meta = index.meta()
        return {"available": True, "index_result_id": result.id, "run_id": result.run_id, "uri": result.payload_uri, "sha256": result.payload_sha256,
                "built_at": meta.get("built_at"), "counts": meta.get("counts"), "skipped": meta.get("skipped"), "sources": meta.get("provenance"), "limitations": LIMITATIONS}


@router.get("/chromosomes")
def chromosomes(principal: PrincipalDep, uow: UowDep, species: Species = "mouse", bin_mb: float = Query(2.0, gt=0.1, le=50)) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        index, _ = _index(session)
        return {"species": species, "items": index.chromosomes(species, bin_mb)}


@router.get("/genes")
def search_genes(principal: PrincipalDep, uow: UowDep, q: str = Query(min_length=1, max_length=60), species: Species = "mouse", limit: int = Query(20, ge=1, le=100)) -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        index, _ = _index(session)
        return {"items": index.search(q, species, limit)}


@router.get("/genes/{query}")
def gene(query: str, principal: PrincipalDep, uow: UowDep, species: Species = "mouse") -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        index, _ = _index(session)
        detail = index.gene_detail(query, species)
    if detail is None:
        raise NotFoundError(f"No {species} gene '{query}' in the reference index.")
    return detail


@router.get("/aging-genes")
def aging_genes(principal: PrincipalDep, uow: UowDep, species: Species = "mouse") -> dict:
    require(principal, "dataset.read")
    with uow() as session:
        index, _ = _index(session)
        items = index.aging_genes(species)
    return {"species": species, "count": len(items), "items": items}


@router.get("/agex-genes")
def agex_genes(principal: PrincipalDep, uow: UowDep, run_id: str | None = None, min_folds: int | None = Query(None, ge=1),
               details: bool = Query(False, description="Add orthologs, ageing annotations, pathways and GO processes per gene (for short lists).")) -> dict:
    """AGE-X's most stable genes (selected in every fold by default), placed on the mouse genome, with the latest enrichment."""
    require(principal, "workflow.read")
    with uow() as session:
        stable = stability_genes(session, run_id, min_folds)
        if stable is None:
            return {"available": False, "message": "No completed aging.gene_stability_audit run with its gene table."}
        opened = open_index(session)
        positions = {g["symbol"]: g for g in opened[0].positions([g["symbol"] for g in stable["genes"]])} if opened else {}
        extra: dict[str, dict] = {}
        if opened and details and len(stable["genes"]) <= 200:
            index = opened[0]
            for g in stable["genes"]:
                d = index.gene_detail(g["symbol"])
                if d:
                    extra[g["symbol"]] = {"orthologs": d["orthologs"], "aging": d["aging"], "pathways": d["pathways"][:6],
                                          "processes": d["go"].get("biological_process", [])[:8]}
        enrichment = latest_enrichment(session, stable["run_id"])
    genes = [g | {"locus": positions.get(g["symbol"])} | extra.get(g["symbol"], {}) for g in stable["genes"]]
    return {"available": True, **{k: v for k, v in stable.items() if k != "genes"}, "genes": genes, "enrichment": enrichment}


@router.get("/agex-genes/{symbol}")
def agex_gene(symbol: str, principal: PrincipalDep, uow: UowDep, run_id: str | None = None) -> dict:
    """How often AGE-X's gene-stability audit selected one gene (0 when it was never selected)."""
    require(principal, "workflow.read")
    with uow() as session:
        stable = stability_genes(session, run_id, 1)
    if stable is None:
        return {"available": False, "message": "No completed aging.gene_stability_audit run with its gene table."}
    row = next((g for g in stable["genes"] if g["symbol"].upper() == symbol.upper()), None)
    return {"available": True, "run_id": stable["run_id"], "n_folds": stable["n_folds"], "symbol": row["symbol"] if row else symbol,
            "selected_folds": row["selected_folds"] if row else 0, "mean_selection_rank": row["mean_selection_rank"] if row else None}


class EnrichmentRequest(Body):
    genes: list[str] = Field(min_length=1, max_length=2000)
    universe: list[str] | None = Field(default=None, description="Genes that could have been selected; defaults to every gene of the species in the index.")
    species: Species = "mouse"
    collections: list[Literal["go_bp", "go_mf", "go_cc", "reactome", "genage", "cellage"]] = ["go_bp", "reactome", "genage", "cellage"]
    min_set_size: int = Field(5, ge=1)
    max_set_size: int = Field(500, ge=2)


@router.post("/enrichment")
def enrichment(body: EnrichmentRequest, principal: PrincipalDep, uow: UowDep) -> dict:
    """Over-representation (hypergeometric, BH FDR). Pass the measured genes as ``universe`` for a fair background."""
    require(principal, "dataset.read")
    with uow() as session:
        index, _ = _index(session)
        universe = body.universe or [r["symbol"] for r in index.con.execute("SELECT symbol FROM genes WHERE species = ?", (body.species,))]
        out = []
        for collection in body.collections:
            single = collection in ("genage", "cellage")
            out.append(enrich(body.genes, universe, index.gene_sets(collection, body.species), collection=collection, restrict_universe=not single,
                              min_size=1 if single else body.min_set_size, max_size=10**6 if single else body.max_set_size))
    return {"species": body.species, "hits": len(body.genes), "universe": len(universe), "default_universe": body.universe is None, "collections": out,
            "limitations": LIMITATIONS}


def _newest(uow, result_type: str) -> dict | None:
    from modules.domain_01_biological_data.service import latest

    with uow() as session:
        return latest(session, result_type)


@router.get("/de")
def differential_expression(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest donor-level differential expression: one summary per tissue and cell type (no gene lists)."""
    require(principal, "evidence.read")
    de = _newest(uow, "genomics_pseudobulk_de")
    if not de:
        return {"available": False, "message": "Not run yet. Run: genesis-x run genomics.pseudobulk_de"}
    contexts = [{k: v for k, v in c.items() if k not in ("volcano", "top_up", "top_down")} for c in de["contexts"]]
    return {"available": True, **{k: v for k, v in de.items() if k != "contexts"}, "contexts": contexts}


@router.get("/de/context")
def differential_expression_context(principal: PrincipalDep, uow: UowDep, key: str = Query(min_length=3, max_length=200)) -> dict:
    """One context of the newest differential expression, with its top genes and volcano sample. ``key`` is ``tissue|cell type``."""
    require(principal, "evidence.read")
    de = _newest(uow, "genomics_pseudobulk_de")
    if not de:
        raise ReadinessError("No differential expression yet. Run: genesis-x run genomics.pseudobulk_de")
    found = next((c for c in de["contexts"] if c["key"] == key), None)
    if found is None:
        raise NotFoundError(f"No tested context '{key}'.")
    return {"run_id": de["run_id"], "fdr": de["fdr"], "baseline_stage": de["baseline_stage"], "contrast_stage": de["contrast_stage"], **found}


@router.get("/networks")
def networks(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest interaction networks and genetic evidence: context summaries and tests (subnetworks via /networks/context)."""
    require(principal, "evidence.read")
    net = _newest(uow, "genomics_network_genetics")
    if not net:
        return {"available": False, "message": "Not run yet. Run: genesis-x run genomics.network_genetics"}
    contexts = [{k: v for k, v in c.items() if k != "subnetwork"} | {"components": c["subnetwork"]["components"][:5], "n_edges": c["subnetwork"]["n_edges"]}
                for c in net["contexts"]]
    return {"available": True, **{k: v for k, v in net.items() if k not in ("contexts", "annotations")}, "contexts": contexts}


@router.get("/networks/context")
def network_context(principal: PrincipalDep, uow: UowDep, key: str = Query(min_length=3, max_length=200)) -> dict:
    """One context's interaction subnetwork with HPA annotations of its genes' human orthologs."""
    require(principal, "evidence.read")
    net = _newest(uow, "genomics_network_genetics")
    if not net:
        raise ReadinessError("No network analysis yet. Run: genesis-x run genomics.network_genetics")
    found = next((c for c in net["contexts"] if c["key"] == key), None)
    if found is None:
        raise NotFoundError(f"No analysed context '{key}'.")
    genes = {n["id"] for n in found["subnetwork"]["nodes"]}
    return {"run_id": net["run_id"], **found, "annotations": {g: a for g, a in net["annotations"].items() if g in genes},
            "tests": [t for t in net["genetics"]["tests"] if t["context"] == key]}
