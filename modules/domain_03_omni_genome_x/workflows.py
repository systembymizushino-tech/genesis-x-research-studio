"""OMNI-GENOME-X workflows: build the reference index, and enrich AGE-X's stable genes.

Inputs are registered dataset versions found by name and checksum-verified before use, so the
index and every enrichment result trace back to exact source files.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import select

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import Dataset, DatasetVersion
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from modules.domain_03_omni_genome_x.config import defaults
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_03_omni_genome_x import LIMITATIONS
from modules.domain_03_omni_genome_x.reference import REQUIRED, SOURCES, build_index

COLLECTIONS = ("go_bp", "reactome", "genage", "cellage")
SINGLE_SET = {"genage", "cellage"}


def _latest_version(session: Any, dataset_name: str) -> DatasetVersion | None:
    dataset = session.execute(select(Dataset).where(Dataset.name == dataset_name)).scalar_one_or_none()
    if dataset is None:
        return None
    return session.execute(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id).order_by(DatasetVersion.created_at.desc())).scalars().first()


def step_locate_sources(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.registry import resolve_version_path, verify_checksum

    sources: dict[str, Any] = {}
    missing: list[str] = []
    with session_scope(ctx.factory) as session:
        for key, (dataset_name, _table, _parser) in SOURCES.items():
            version = _latest_version(session, dataset_name)
            if version is None:
                missing.append(dataset_name)
                continue
            check = verify_checksum(version)
            if version.checksum_sha256 and not check.get("verified"):
                raise ReadinessError(f"Registered file for '{dataset_name}' does not match its checksum.", details=check)
            sources[key] = {"dataset": dataset_name, "dataset_version_id": version.id, "version": version.version, "uri": version.uri,
                            "sha256": version.checksum_sha256, "path": str(resolve_version_path(version))}
    absent_required = [k for k in REQUIRED if k not in sources]
    if absent_required:
        raise ReadinessError(
            "GENCODE M39 is not registered. Run: genesis-x data fetch --tier 1 --register",
            details={"missing": missing},
        )
    ctx.log(f"{len(sources)} sources located; missing: {missing}")
    return {"sources": sources, "missing": missing}


def step_build_index(ctx: StepContext) -> dict[str, Any]:
    located = ctx.upstream["locate_sources"]["sources"]
    paths = {k: Path(v["path"]) for k, v in located.items()}
    out = ctx.workdir / "reference-index.sqlite"
    provenance = {k: {kk: vv for kk, vv in v.items() if kk != "path"} for k, v in located.items()}
    meta = build_index(paths, out, provenance=provenance, log=ctx.log)
    passport = build_passport(inputs=list(paths.values()), outputs=[out], configuration={"sources": sorted(paths)}, limitations=LIMITATIONS,
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type="genomics_reference_index", path=out, summary={"counts": meta["counts"], "skipped": meta["skipped"], "built_at": meta["built_at"]},
                  lineage={"sources": provenance})
    return {"counts": meta["counts"], "skipped": meta["skipped"]}


def _measured_genes(ctx: StepContext, dataset_ref: dict[str, Any], cell_type: str | None) -> list[str]:
    """Genes detected in the analysed cells: the genes that could have been selected."""
    import numpy as np

    from genesis_x_data.ingestion import open_h5ad_readonly
    from genesis_x_data.registry import get_version, resolve_version_path, verify_checksum
    from modules.domain_02_age_x.evaluation import normalize_gene_names

    with session_scope(ctx.factory) as session:
        version = get_version(session, dataset_ref["dataset_version_id"])
        check = verify_checksum(version)
        if version.checksum_sha256 and not check.get("verified"):
            raise ReadinessError("Dataset file does not match its registered checksum.", details=check)
        path = resolve_version_path(version)
    adata, _description = open_h5ad_readonly(path)
    gene_column = ctx.param("gene_column")
    names = np.asarray(normalize_gene_names(adata.var[gene_column] if gene_column in adata.var.columns else adata.var_names))
    mask = np.ones(adata.n_obs, dtype=bool)
    if cell_type and "cell_type" in adata.obs.columns:
        mask = (adata.obs["cell_type"].astype(str) == cell_type).to_numpy()
    matrix = adata.X[np.flatnonzero(mask)] if hasattr(adata, "X") else None
    if matrix is None:
        return [str(n) for n in names]
    totals = np.asarray(matrix.sum(axis=0)).ravel()
    return [str(n) for n in names[totals > 0]]


def step_gene_list(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_03_omni_genome_x.service import stability_genes

    min_folds = ctx.param("min_selected_folds")
    with session_scope(ctx.factory) as session:
        stable = stability_genes(session, ctx.param("source_run_id") or None, int(min_folds) if min_folds else None)
    if stable is None:
        raise ReadinessError("No completed aging.gene_stability_audit run with its gene table was found. Run it first.")
    universe = _measured_genes(ctx, stable["dataset_ref"], stable.get("cell_type"))
    ctx.log(f"{len(stable['genes'])} genes from run {stable['run_id']}; universe {len(universe)} detected genes")
    return {"source_run_id": stable["run_id"], "n_folds": stable["n_folds"], "min_folds": stable["min_folds"], "cell_type": stable.get("cell_type"),
            "dataset_ref": stable["dataset_ref"], "hits": [g["symbol"] for g in stable["genes"]], "universe": universe}


def step_enrich(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_03_omni_genome_x.enrichment import enrich
    from modules.domain_03_omni_genome_x.service import index_file, open_index

    genes = ctx.upstream["gene_list"]
    with session_scope(ctx.factory) as session:
        opened = open_index(session)
        if opened is None:
            raise ReadinessError("No genome reference index yet. Run genomics.build_reference_index first.")
        index, index_result = opened
        index_id, index_path = index_result.id, index_file(index_result)
    collections = ctx.param("collections") or ",".join(COLLECTIONS)
    results = []
    for collection in [c.strip() for c in str(collections).split(",") if c.strip()]:
        sets = index.gene_sets(collection, "mouse")
        single = collection in SINGLE_SET
        out = enrich(genes["hits"], genes["universe"], sets, collection=collection, restrict_universe=not single,
                     min_size=1 if single else int(ctx.param("min_set_size")),
                     max_size=10**6 if single else int(ctx.param("max_set_size")))
        results.append(out)
        ctx.log(f"{collection}: {out['sets_tested']} sets tested, {sum(r['q_value'] < 0.05 for r in out['results'])} with q < 0.05")
    payload = {
        "source_run_id": genes["source_run_id"], "hits": genes["hits"], "universe_size": len(genes["universe"]), "cell_type": genes["cell_type"],
        "min_folds": genes["min_folds"], "n_folds": genes["n_folds"], "collections": results, "index_result_id": index_id,
        "limitations": [*LIMITATIONS, "Over-representation among genes chosen by a classifier says which annotations those genes share, not that the pathway changes with age."],
    }
    table = [{k: (";".join(v) if isinstance(v, list) else v) for k, v in r.items()} for c in results for r in c["results"]]
    paths = [write_json(ctx.workdir / "enrichment.json", payload), write_csv(ctx.workdir / "enrichment.csv", table)]
    passport = build_passport(inputs=[index_path], outputs=paths, configuration={k: ctx.param(k) for k in ("min_set_size", "max_set_size", "collections", "min_selected_folds")},
                              limitations=payload["limitations"], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    top = [{"collection": r["collection"], "name": r["name"], "overlap": r["overlap"], "set_size": r["set_size"], "q_value": r["q_value"]}
           for c in results for r in c["results"][:3]]
    record_result(ctx, result_type="genomics_enrichment", path=paths[0], summary={"hits": len(genes["hits"]), "universe": len(genes["universe"]), "top": top},
                  lineage={"source_run_id": genes["source_run_id"], "index_result_id": index_id, "dataset": genes["dataset_ref"]})
    return {"collections": [{"collection": c["collection"], "sets_tested": c["sets_tested"], "significant": sum(r["q_value"] < 0.05 for r in c["results"])} for c in results]}


def register() -> None:
    register_workflow(WorkflowDef(
        id="genomics.build_reference_index", version="1.0", title="Build the genome reference index (GENCODE, MGI, GO, Reactome, HAGR)", module="genomics",
        default_parameters=defaults("genomics.build_reference_index"),
        steps=(StepDef("locate_sources", step_locate_sources), StepDef("build", step_build_index, depends_on=("locate_sources",))),
        description="Parses the registered tier 1 reference datasets into a checksummed SQLite index with provenance.",
    ))
    register_workflow(WorkflowDef(
        id="genomics.enrichment", version="1.0", title="Pathway and ageing-gene enrichment of AGE-X's stable genes", module="genomics",
        default_parameters=defaults("genomics.enrichment"),
        steps=(StepDef("gene_list", step_gene_list), StepDef("enrich", step_enrich, depends_on=("gene_list",))),
        description="Hypergeometric over-representation with Benjamini-Hochberg FDR; background = genes detected in the analysed cells.",
    ))
    from modules.domain_03_omni_genome_x.de_workflow import WORKFLOW as DE, step_de

    register_workflow(WorkflowDef(
        id=DE, version="1.0", title="Donor-level differential expression with age, per tissue and cell type", module="genomics",
        default_parameters=defaults(DE),
        steps=(StepDef("differential_expression", step_de, description="Moderated linear model on donor pseudobulk in every context with enough donors; BH FDR"),),
        description="Tests the oldest against the youngest stage in every tissue and cell type of the harmonised pseudobulk, donors as replicates.",
        estimated_cost_units=1.0,
    ))
    from modules.domain_03_omni_genome_x.network_workflow import register as register_network

    register_network()
