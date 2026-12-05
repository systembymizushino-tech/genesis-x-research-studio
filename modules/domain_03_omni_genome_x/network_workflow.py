"""Workflow ``genomics.network_genetics``: STRING interaction networks and human genetic evidence for the
age-associated genes of every context in the newest ``genomics.pseudobulk_de`` run.

For each tissue x cell-type context with at least ``min_hits`` significant genes:

* **Network:** do the hits interact with each other more than degree-matched random genes from the same
  context's tested genes (STRING, high confidence)? The induced subnetwork, its modules and hubs are kept
  for display, with Human Protein Atlas annotations of the hubs' human orthologs.
* **Genetics:** are genes near genome-wide significant GWAS hits for ageing-related traits, or with a
  significant LongevityMap association, over-represented among the hits? Hypergeometric tests against the
  context's tested genes, Benjamini-Hochberg FDR across every test.
"""
from __future__ import annotations

import csv
import gzip
import io
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_03_omni_genome_x.config import defaults

WORKFLOW = "genomics.network_genetics"
RESULT = "genomics_network_genetics"
LIMITATIONS = [
    "STRING edges combine experiments, co-expression, text mining and databases; an edge is evidence of association, not of a direct physical interaction in this tissue.",
    "Mouse genes are mapped to human through MGI homology classes; genes without a human ortholog cannot carry GWAS or LongevityMap evidence.",
    "The GWAS Catalog maps associations to nearby genes by position; a mapped gene is a candidate, not the causal gene.",
    "Trait groups are defined by phrases in config.yaml; the traits each matched are listed so the definition can be checked.",
]


def _registered(session, name: str):
    from modules.domain_02_age_x.mechanisms import _registered_path

    return _registered_path(session, name)


def hpa_annotations(path: Path, genes: set[str]) -> dict[str, dict[str, str]]:
    keep = ("RNA tissue specificity", "Secretome location", "Protein class", "Subcellular main location")
    out = {}
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".tsv"))
        with z.open(name) as handle:
            for r in csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8"), delimiter="\t"):
                g = (r.get("Gene") or "").upper()
                if g in genes:
                    out[g] = {k: r.get(k) or "" for k in keep}
    return out


def step_network(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_provenance import resolve_uri
    from modules.domain_01_biological_data.service import latest
    from modules.domain_02_age_x import atlas as A
    from modules.domain_03_omni_genome_x import gwas as G
    from modules.domain_03_omni_genome_x import network as N
    from modules.domain_03_omni_genome_x.service import open_index

    with session_scope(ctx.factory) as session:
        de = latest(session, "genomics_pseudobulk_de")
        if ctx.param("de_run_id"):
            from sqlalchemy import select

            from genesis_x_core.storage.orm import Result
            from modules.domain_01_biological_data.service import _load

            row = session.execute(select(Result).where(Result.run_id == ctx.param("de_run_id"), Result.result_type == "genomics_pseudobulk_de")).scalars().first()
            de = _load(row) if row else None
        paths = {n: _registered(session, n) for n in ("string_mouse", "gencode_mouse_m39", "gwas_catalog_associations", "longevitymap", "hpa_proteinatlas")}
        opened = open_index(session)
    if not de:
        raise ReadinessError("No differential expression yet. Run: genesis-x run genomics.pseudobulk_de")
    if not opened:
        raise ReadinessError("No genome reference index yet. Run: genesis-x run genomics.build_reference_index")
    for need in ("string_mouse", "gencode_mouse_m39"):
        if not paths[need]:
            raise ReadinessError(f"'{need}' is not registered; the network needs it.")
    index, index_row = opened
    fdr_cut, min_hits = float(ctx.param("fdr")), int(ctx.param("min_hits"))
    tested: dict[str, set[str]] = defaultdict(set)
    hits: dict[str, dict[str, float]] = defaultdict(dict)
    with gzip.open(resolve_uri(f"results://{de['run_id']}/de-results.csv.gz"), "rt", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            g = r["symbol"].upper()
            tested[r["context"]].add(g)
            if float(r["fdr"]) < fdr_cut:
                hits[r["context"]][g] = float(r["log2fc"])
    ctx.log("mapping STRING proteins to genes (GENCODE)")
    proteins = N.protein_symbols(paths["gencode_mouse_m39"][0])
    ctx.log("loading STRING links")
    net = N.load_links(paths["string_mouse"][0], proteins, min_score=int(ctx.param("string_min_score")))
    adj = net["adjacency"]
    ctx.check_cancelled()
    active = [c for c in de["contexts"] if len(hits.get(c["key"], {})) >= min_hits]
    # genetics: trait gene sets in mouse symbols
    groups = ctx.param("trait_groups") or {}
    gw = G.gwas_genes(paths["gwas_catalog_associations"][0], groups, p_max=float(ctx.param("gwas_p_max"))) if paths["gwas_catalog_associations"] else None
    human_sets: dict[str, set[str]] = {g: set(v["genes"]) for g, v in (gw or {"groups": {}})["groups"].items()}
    if paths["longevitymap"]:
        human_sets["longevitymap"] = A.longevitymap_genes(paths["longevitymap"][0])
    h2m = A.human_to_mouse(index, set().union(*human_sets.values())) if human_sets else {}
    mouse_sets = {g: set().union(*(h2m.get(h, set()) for h in hs)) if hs else set() for g, hs in human_sets.items()}
    contexts, tests = [], []
    for i, c in enumerate(active):
        key = c["key"]
        hit = set(hits[key])
        enr = N.interaction_enrichment(hit, tested[key], adj, n_random=int(ctx.param("n_random")), seed=int(ctx.param("seed")) + i)
        sub = N.subnetwork(hit, adj, net["edges"], max_nodes=int(ctx.param("max_nodes")))
        for n in sub["nodes"]:
            n["log2fc"] = hits[key].get(n["id"])
        contexts.append({"key": key, "tissue": c["tissue"], "cell_type": c["cell_type"], "n_tested": len(tested[key]), "n_hits": len(hit),
                         "up": sum(1 for v in hits[key].values() if v > 0), "down": sum(1 for v in hits[key].values() if v < 0),
                         "enrichment": enr, "subnetwork": sub})
        for group, genes in mouse_sets.items():
            tests.append({"group": group, "context": key, **G.overlap(hit, tested[key], genes)})
        ctx.check_cancelled()
    q = G.bh([t["p"] for t in tests])
    for t, v in zip(tests, q, strict=True):
        t["fdr"] = float(v)
    shown = {n["id"] for c in contexts for n in c["subnetwork"]["nodes"]}
    m2h = A.mouse_to_human(index, shown) if shown else {}
    hpa = hpa_annotations(paths["hpa_proteinatlas"][0], set().union(*m2h.values())) if (paths["hpa_proteinatlas"] and m2h) else {}
    annotations = {g: {"human": sorted(m2h.get(g, set())), **(hpa.get(sorted(m2h[g])[0]) if m2h.get(g) and sorted(m2h[g])[0] in hpa else {})} for g in sorted(shown)}
    index.close()
    p_net = G.bh([c["enrichment"]["p"] for c in contexts if c["enrichment"].get("tested")])
    k = 0
    for c in contexts:
        if c["enrichment"].get("tested"):
            c["enrichment"]["fdr"] = float(p_net[k])
            k += 1
    report = {
        "status": "completed_network_genetics", "de_run": de["run_id"], "fdr": fdr_cut,
        "string": {k: net[k] for k in ("proteins_in_file", "proteins_mapped", "min_score")} | {"edges": len(net["edges"]), "genes_in_network": len(adj),
                                                                                              "mapping_coverage": net["proteins_mapped"] / max(net["proteins_in_file"], 1)},
        "contexts": contexts, "skipped": [{"key": c["key"], "hits": len(hits.get(c["key"], {}))} for c in de["contexts"] if c not in active],
        "genetics": {"gwas": None if gw is None else {"rows_read": gw["rows_read"], "p_max": gw["p_max"],
                                                       "groups": {g: {kk: v[kk] for kk in ("n_genes", "n_studies", "traits")} | {"mouse_orthologs": len(mouse_sets.get(g, ()))}
                                                                  for g, v in gw["groups"].items()}},
                     "longevitymap": {"human_genes": len(human_sets["longevitymap"]), "mouse_orthologs": len(mouse_sets["longevitymap"])} if "longevitymap" in human_sets else None,
                     "tests": sorted(tests, key=lambda t: t["p"])},
        "annotations": annotations,
        "sources": {"de_run": de["run_id"], "reference_index_result": index_row.id, **{k: v[1] for k, v in paths.items() if v}},
        "limitations": LIMITATIONS,
    }
    path = write_json(ctx.workdir / "network-genetics.json", report)
    table = write_csv(ctx.workdir / "genetic-overlaps.csv", [{k: (";".join(v) if isinstance(v, list) else v) for k, v in t.items()} for t in report["genetics"]["tests"]])
    passport = build_passport(inputs=[paths[k][0] for k in ("string_mouse", "gwas_catalog_associations", "longevitymap") if paths[k]], outputs=[path, table],
                              configuration={k: ctx.param(k) for k in defaults(WORKFLOW)} | {"upstream": {"de_run": de["run_id"]}}, random_seeds={"null_sets": int(ctx.param("seed"))}, limitations=LIMITATIONS,
                              establishes=["Whether each context's age-associated genes form a connected interaction network beyond chance, and whether they include more genes near ageing-related GWAS hits than expected."],
                              does_not_establish=["Direct physical interactions in these cells.", "Which gene at a GWAS locus is causal.", "That the genetic association acts through the expression change."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    tested_ctx = [c for c in contexts if c["enrichment"].get("tested")]
    summary = {"contexts": len(contexts), "networks_beyond_random": sum(1 for c in tested_ctx if c["enrichment"]["fdr"] < 0.05),
               "genetic_overlaps_fdr05": sum(1 for t in tests if t["fdr"] < 0.05), "string_coverage": round(report["string"]["mapping_coverage"], 4)}
    record_result(ctx, result_type=RESULT, path=path, summary=summary, lineage={"de_run": de["run_id"]})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW, version="1.0", title="Interaction networks and human genetic evidence for age-associated genes", module="genomics",
        default_parameters=defaults(WORKFLOW),
        steps=(StepDef("network", step_network, description="STRING subnetworks with degree-matched nulls; GWAS Catalog and LongevityMap overlaps with FDR; HPA annotations"),),
        description="Asks whether each context's age-associated genes interact more than chance and whether they sit near ageing-related GWAS hits.",
        estimated_cost_units=2.0,
    ))
