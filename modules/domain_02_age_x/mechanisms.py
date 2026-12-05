"""Domain 02 workflows across tissues: the Aging Mechanism Atlas, senescence and SASP scores, and tissue ageing signatures.

``aging.mechanism_atlas``      the twelve hallmarks: gene sets, curated and genetic evidence, expression with age, interventions
``aging.senescence_scores``    CellAge inducers and inhibitors, the senescence meta-signatures and SASP, scored by donor
``aging.tissue_signatures``    shared and tissue-specific age-associated genes from genomics.pseudobulk_de

All three read the donor-level harmonised pseudobulk (Domain 01) or the differential expression built on it
(Domain 03), so the donor is always the unit of analysis.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_json
from modules.domain_02_age_x.config import defaults

ATLAS = "aging.mechanism_atlas"
SENESCENCE = "aging.senescence_scores"
SIGNATURES = "aging.tissue_signatures"
SET_LIMITATIONS = [
    "Scores are associations with recorded age stage across donors; each donor has one age, so donor and age effects are confounded.",
    "Gene sets come from annotations that favour well-studied genes; a hallmark's score is not a measurement of the process.",
    "Random matched gene sets show whether a set moves more than co-expressed genes in general; with 9 to 15 donors per context the p-values are coarse.",
    "Most gene sets correlate negatively with age within a context, and so do random sets of the same expression level: a global shift (for example in library composition), so a set's rho is read against the random median, not against zero.",
]


def _registered_path(session, name: str) -> tuple[Path, dict[str, Any]] | None:
    from sqlalchemy import select

    from genesis_x_core.storage.orm import Dataset, DatasetVersion
    from genesis_x_data.registry import resolve_version_path, verify_checksum

    row = session.execute(select(DatasetVersion).join(Dataset, Dataset.id == DatasetVersion.dataset_id).where(Dataset.name == name)
                          .order_by(DatasetVersion.created_at.desc())).scalars().first()
    if row is None:
        return None
    check = verify_checksum(row)
    if row.checksum_sha256 and not check.get("verified"):
        raise ReadinessError(f"Registered file for '{name}' does not match its checksum.", details=check)
    path = resolve_version_path(row)
    return (path, {"dataset": name, "dataset_version_id": row.id, "sha256": row.checksum_sha256}) if path.is_file() else None


def _contexts(adata, *, min_donors: int, min_stages: int) -> list[tuple[str, str, np.ndarray]]:
    out = []
    for (tissue, cell_type), part in adata.obs.groupby(["tissue", "cell_type"], observed=True):
        if len(part) >= min_donors and part["stage"].nunique() >= min_stages:
            out.append((str(tissue), str(cell_type), np.flatnonzero(adata.obs.index.isin(part.index))))
    return out


def _score_contexts(adata, sets: dict[str, set[str]], ctx: StepContext) -> list[dict[str, Any]]:
    from modules.domain_02_age_x.genesets import context_matrix, months_of, score_sets

    X = adata.X.toarray() if hasattr(adata.X, "toarray") else np.asarray(adata.X)
    symbols = adata.var["feature_name"].astype(str).to_numpy()
    out = []
    for i, (tissue, cell_type, idx) in enumerate(_contexts(adata, min_donors=int(ctx.param("min_donors")), min_stages=int(ctx.param("min_stages")))):
        Z, genes, mean = context_matrix(X[idx], symbols, min_cpm=float(ctx.param("min_cpm")))
        stages = adata.obs["stage"].astype(str).to_numpy()[idx]
        months = months_of(stages)
        scores = score_sets(Z, genes, mean, months, sets, min_genes=int(ctx.param("min_genes")), n_random=int(ctx.param("n_random")),
                            n_perm=int(ctx.param("n_permutations")), seed=int(ctx.param("seed")) + i)
        out.append({"key": f"{tissue}|{cell_type}", "tissue": tissue, "cell_type": cell_type, "n_donors": int(len(idx)), "n_genes_expressed": len(genes),
                    "donors": adata.obs["donor_id"].astype(str).to_numpy()[idx].tolist(), "stages": stages.tolist(), "sets": scores})
        ctx.check_cancelled()
    return out


def _de_hits(session, run_id: str | None) -> tuple[dict[str, dict[str, set[str]]], str | None]:
    """{context: {"up": {SYMBOL}, "down": {SYMBOL}}} from the newest genomics.pseudobulk_de run (significant genes)."""
    import csv
    import gzip

    from modules.domain_01_biological_data.service import latest

    report = latest(session, "genomics_pseudobulk_de")
    if not report:
        return {}, None
    from genesis_x_provenance import resolve_uri

    table = resolve_uri(f"results://{report['run_id']}/de-results.csv.gz")
    hits: dict[str, dict[str, set[str]]] = {}
    with gzip.open(table, "rt", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            if float(r["fdr"]) < float(report["fdr"]):
                hits.setdefault(r["context"], {"up": set(), "down": set()})["up" if float(r["log2fc"]) > 0 else "down"].add(r["symbol"].upper())
    return hits, report["run_id"]


def _passport(ctx: StepContext, workflow: str, outputs: list[Path], inputs: list[Path], limitations: list[str], establishes: str, upstream: dict[str, Any]) -> None:
    passport = build_passport(inputs=inputs, outputs=outputs, configuration={k: ctx.param(k) for k in defaults(workflow)} | {"upstream": upstream},
                              random_seeds={"sets": int(ctx.param("seed"))} if "seed" in defaults(workflow) else {},
                              limitations=limitations, establishes=[establishes], does_not_establish=["That age causes the change.", "That the change holds in other cohorts or species."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))


def direction_counts(scored: list[dict[str, Any]]) -> dict[str, int]:
    """Contexts where a set is beyond its matched random sets, split by side of the random distribution.

    Up and down are relative to the random sets (the percentile of rho among them), not the sign of rho:
    nearly every gene set falls with age in these data, so a set that falls less than random ones counts as up.
    """
    return {"up_beyond_random": sum(1 for e in scored if e["beyond_random"] and e["random_percentile"] > 0.5),
            "down_beyond_random": sum(1 for e in scored if e["beyond_random"] and e["random_percentile"] < 0.5)}


def step_atlas(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.service import harmonised_pseudobulk
    from modules.domain_02_age_x import atlas as A
    from modules.domain_02_age_x.genesets import descendants, load_go, resolve_terms
    from modules.domain_03_omni_genome_x.service import open_index, stability_genes
    from modules.domain_11_knowledge_graph.workflows import open_graph

    with session_scope(ctx.factory) as session:
        loaded = harmonised_pseudobulk(session, ctx.param("pseudobulk_run_id") or None)
        if loaded is None:
            raise ReadinessError("No harmonised pseudobulk yet. Run: genesis-x run data.harmonised_pseudobulk")
        opened = open_index(session)
        if not opened:
            raise ReadinessError("No genome reference index yet. Run: genesis-x run genomics.build_reference_index")
        index, index_row = opened
        go = _registered_path(session, "go_basic")
        if go is None:
            raise ReadinessError("GO (go_basic) is not registered.")
        sources = {name: _registered_path(session, name) for name in ("drugage", "longevitymap")}
        graph = open_graph(session)
        stable = stability_genes(session)
        de_hits, de_run = _de_hits(session, None)
    adata, pb_ref = loaded
    names, children, _ = load_go(go[0])
    aging = A.aging_genes(index)
    longevity_h = A.longevitymap_genes(sources["longevitymap"][0]) if sources["longevitymap"] else None
    drugs = A.drugage(sources["drugage"][0]) if sources["drugage"] else None
    stable_set = {str(g["symbol"]).upper() for g in (stable or {}).get("genes", [])}
    hallmarks, sets = [], {}
    for h in A.HALLMARKS:
        found, missing = resolve_terms(h["go"], names)
        terms = descendants(found, children)
        genes = A.go_genes(index, terms) if terms else set()
        hallmarks.append({**{k: h[k] for k in ("id", "title", "group")}, "go_terms": [{"name": n, "id": names[n]} for n in h["go"] if n in names],
                          "missing_terms": missing, "n_terms_with_descendants": len(terms), "genes": genes, "no_source": h.get("no_source")})
        if genes:
            sets[h["id"]] = genes
    contexts = _score_contexts(adata, sets, ctx)
    m2h = A.mouse_to_human(index, set().union(*sets.values())) if sets else {}
    lm_mouse = set()
    if longevity_h is not None:
        lm_mouse = {m for m, hs in m2h.items() if hs & longevity_h}
    rows = []
    for h in hallmarks:
        genes = h.pop("genes")
        human = set().union(*(m2h.get(g, set()) for g in genes)) if genes else set()
        evidence = {
            "genes": len(genes),
            "genage_human": len(genes & aging.get("GenAge human", set())), "genage_models": len(genes & aging.get("GenAge model organisms", set())),
            "cellage": len(genes & aging.get("CellAge", set())),
            "longevitymap": len(genes & lm_mouse) if longevity_h is not None else None,
            "agex_stable": sorted(genes & stable_set),
        }
        expression = []
        for c in contexts:
            s = c["sets"].get(h["id"])
            if s is None:
                continue
            hits = de_hits.get(c["key"], {"up": set(), "down": set()})
            expression.append({"key": c["key"], "tissue": c["tissue"], "cell_type": c["cell_type"], "n_donors": c["n_donors"],
                               **{k: s.get(k) for k in ("scored", "n_genes", "rho", "p", "random_percentile", "random_rho_median", "beyond_random", "reason")},
                               "de_up": len(genes & hits["up"]), "de_down": len(genes & hits["down"])})
        scored = [e for e in expression if e.get("scored")]
        interventions = A.compounds_for_genes(graph[0], human, drugs) if (graph and drugs is not None and human) else None
        rows.append({**h, "evidence": evidence, "expression": expression, "interventions": interventions,
                     "summary": {"contexts_scored": len(scored), **direction_counts(scored),
                                 "median_rho": float(np.median([e["rho"] for e in scored])) if scored else None,
                                 "median_rho_vs_random": float(np.median([e["rho"] - e["random_rho_median"] for e in scored])) if scored else None}})
    report = {
        "status": "completed_mechanism_atlas", "hallmarks": rows,
        "contexts": [{k: c[k] for k in ("key", "tissue", "cell_type", "n_donors", "n_genes_expressed", "donors", "stages")} for c in contexts],
        "donor_scores": {c["key"]: {h: s["donor_scores"] for h, s in c["sets"].items() if s.get("scored")} for c in contexts},
        "sources": {"pseudobulk": pb_ref, "reference_index_result": index_row.id, "go": go[1], "drugage": sources["drugage"][1] if sources["drugage"] else None,
                    "longevitymap": sources["longevitymap"][1] if sources["longevitymap"] else None, "hetionet_run": graph[1].run_id if graph else None,
                    "de_run": de_run, "stability_run": (stable or {}).get("run_id")},
        "limitations": SET_LIMITATIONS + ["Interventions are compounds that bind a hallmark gene in Hetionet and appear in DrugAge by exact name; binding does not show the lifespan effect works through that hallmark."],
    }
    path = write_json(ctx.workdir / "atlas.json", report)
    _passport(ctx, ATLAS, [path], [go[0]], report["limitations"], "How each hallmark's genes move with age across tissues and cell types, and which lifespan-tested compounds touch them.", report["sources"])
    summary = {"hallmarks": len(rows), "contexts": len(contexts),
               "most_changed": sorted(((r["summary"]["up_beyond_random"] + r["summary"]["down_beyond_random"], r["title"]) for r in rows), reverse=True)[0][1] if rows else None}
    record_result(ctx, result_type="aging_mechanism_atlas", path=path, summary=summary, lineage={"pseudobulk": pb_ref})
    return summary


def step_senescence(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.service import harmonised_pseudobulk
    from modules.domain_02_age_x import atlas as A
    from modules.domain_03_omni_genome_x.service import open_index

    with session_scope(ctx.factory) as session:
        loaded = harmonised_pseudobulk(session, ctx.param("pseudobulk_run_id") or None)
        if loaded is None:
            raise ReadinessError("No harmonised pseudobulk yet. Run: genesis-x run data.harmonised_pseudobulk")
        opened = open_index(session)
        if not opened:
            raise ReadinessError("No genome reference index yet. Run: genesis-x run genomics.build_reference_index")
        index, _ = opened
        paths = {n: _registered_path(session, n) for n in ("cellage_genes", "cellage_signatures", "hpa_proteinatlas")}
    if not paths["cellage_genes"] or not paths["cellage_signatures"]:
        raise ReadinessError("CellAge (cellage_genes, cellage_signatures) is not registered.")
    adata, pb_ref = loaded
    secreted = A.hpa_secreted(paths["hpa_proteinatlas"][0]) if paths["hpa_proteinatlas"] else None
    human_sets = A.cellage_sets(paths["cellage_genes"][0], paths["cellage_signatures"][0], secreted)
    h2m = A.human_to_mouse(index, set().union(*human_sets.values()))
    sets = {k: set().union(*(h2m.get(g, set()) for g in v)) if v else set() for k, v in human_sets.items()}
    contexts = _score_contexts(adata, sets, ctx)
    titles = {"cellage_inducers": "CellAge: genes that induce senescence", "cellage_inhibitors": "CellAge: genes that inhibit senescence",
              "senescence_up": "Senescence meta-signature, up", "senescence_down": "Senescence meta-signature, down",
              "sasp": "SASP: up in senescence and secreted (HPA)"}
    report = {
        "status": "completed_senescence_scores",
        "sets": [{"id": k, "title": titles[k], "human_genes": len(human_sets[k]), "mouse_genes": len(sets[k]), "examples": sorted(human_sets[k])[:24]} for k in sets],
        "contexts": [{**{k: c[k] for k in ("key", "tissue", "cell_type", "n_donors", "donors", "stages")}, "sets": c["sets"]} for c in contexts],
        "sasp_available": secreted is not None,
        "sources": {"pseudobulk": pb_ref, **{k: v[1] for k, v in paths.items() if v}},
        "limitations": SET_LIMITATIONS + ["CellAge sets are human; mouse genes come through MGI orthologs.", "SASP here is a data-derived proxy: genes up in the senescence meta-signature whose proteins the Human Protein Atlas lists as secreted."],
    }
    path = write_json(ctx.workdir / "senescence.json", report)
    _passport(ctx, SENESCENCE, [path], [p[0] for p in paths.values() if p], report["limitations"], "How senescence and SASP gene sets move with age in each tissue and cell type, at the donor level.", report["sources"])
    up = sum(1 for c in contexts for k, s in c["sets"].items() if k == "sasp" and s.get("scored") and s["beyond_random"] and s["random_percentile"] > 0.5)
    summary = {"contexts": len(contexts), "sets": len(sets), "sasp_up_beyond_random": up}
    record_result(ctx, result_type="aging_senescence_scores", path=path, summary=summary, lineage={"pseudobulk": pb_ref})
    return summary


def step_signatures(ctx: StepContext) -> dict[str, Any]:
    import csv
    import gzip

    from genesis_x_provenance import resolve_uri
    from modules.domain_01_biological_data.service import latest
    from modules.domain_03_omni_genome_x.service import stability_genes

    with session_scope(ctx.factory) as session:
        report = latest(session, "genomics_pseudobulk_de")
        stable = stability_genes(session)
    if not report:
        raise ReadinessError("No differential expression yet. Run: genesis-x run genomics.pseudobulk_de")
    fdr = float(ctx.param("fdr"))
    lfc: dict[str, dict[str, float]] = {}
    sig: dict[str, dict[str, int]] = {}
    with gzip.open(resolve_uri(f"results://{report['run_id']}/de-results.csv.gz"), "rt", encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            g = r["symbol"]
            lfc.setdefault(r["context"], {})[g] = float(r["log2fc"])
            if float(r["fdr"]) < fdr:
                sig.setdefault(g, {})[r["context"]] = 1 if float(r["log2fc"]) > 0 else -1
    contexts = [c["key"] for c in report["contexts"]]
    active = [c for c in contexts if sum(1 for g in sig.values() if c in g) >= int(ctx.param("min_hits"))]
    tissue_of = {c["key"]: c["tissue"] for c in report["contexts"]}
    corr = []
    from scipy import stats as st

    for i, a in enumerate(active):
        for b in active[i + 1:]:
            shared = sorted(set(lfc[a]) & set(lfc[b]))
            if len(shared) >= 100:
                corr.append({"a": a, "b": b, "n_genes": len(shared), "spearman": float(st.spearmanr([lfc[a][g] for g in shared], [lfc[b][g] for g in shared]).statistic)})
    genes = []
    for g, hits in sig.items():
        tissues = sorted({tissue_of[c] for c in hits})
        up, down = sum(1 for v in hits.values() if v > 0), sum(1 for v in hits.values() if v < 0)
        genes.append({"gene": g, "contexts": len(hits), "tissues": tissues, "up": up, "down": down, "consistent": up == 0 or down == 0,
                      "direction": "up" if down == 0 else "down" if up == 0 else "mixed", "where": sorted(hits)})
    genes.sort(key=lambda r: (-len(r["tissues"]), -r["contexts"], r["gene"]))
    shared_genes = [g for g in genes if len(g["tissues"]) >= int(ctx.param("min_tissues_shared")) and g["consistent"]]
    specific = {}
    for t in sorted(set(tissue_of.values())):
        only = [g for g in genes if g["tissues"] == [t]]
        specific[t] = {"n": len(only), "top": [g["gene"] for g in sorted(only, key=lambda r: -r["contexts"])[:20]]}
    stable_set = {str(x["symbol"]).upper() for x in (stable or {}).get("genes", [])}
    agex = [g for g in genes if g["gene"].upper() in stable_set]
    out = {"status": "completed_tissue_signatures", "de_run": report["run_id"], "fdr": fdr, "contexts": contexts, "active_contexts": active,
           "correlations": corr, "shared": shared_genes[:200], "n_shared": len(shared_genes), "tissue_specific": specific,
           "n_genes_significant": len(genes), "agex_stable_overlap": [{"gene": g["gene"], "where": g["where"], "direction": g["direction"]} for g in agex],
           "limitations": ["A gene counted as tissue-specific may only have reached significance in one tissue; absence of significance elsewhere is not evidence of no change.",
                           "Contexts with two donors at a stage have little power, so most shared-gene counts are lower bounds."]}
    path = write_json(ctx.workdir / "tissue-signatures.json", out)
    _passport(ctx, SIGNATURES, [path], [], out["limitations"], "Which age-associated genes recur across tissues and cell types and which are seen in one tissue only.", {"de_run": report["run_id"]})
    summary = {"active_contexts": len(active), "n_shared": len(shared_genes), "n_genes_significant": len(genes)}
    record_result(ctx, result_type="aging_tissue_signatures", path=path, summary=summary, lineage={"de_run": report["run_id"]})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=ATLAS, version="1.0", title="Aging Mechanism Atlas: hallmarks, evidence and interventions", module="aging",
        default_parameters=defaults(ATLAS),
        steps=(StepDef("atlas", step_atlas, description="Hallmark gene sets from GO, evidence layers, donor-level scores with age per context, DrugAge compounds via Hetionet"),),
        description="Lays out each hallmark of ageing with the platform's evidence: curated genes, human genetics, AGE-X, expression with age and interventions.",
        estimated_cost_units=2.0,
    ))
    register_workflow(WorkflowDef(
        id=SENESCENCE, version="1.0", title="Senescence and SASP scores by donor", module="aging",
        default_parameters=defaults(SENESCENCE),
        steps=(StepDef("senescence", step_senescence, description="CellAge sets and the SASP proxy, scored per donor in every context and tested against age"),),
        description="Asks whether senescence and SASP gene sets rise with age in each tissue and cell type, against matched random sets.",
        estimated_cost_units=1.0,
    ))
    register_workflow(WorkflowDef(
        id=SIGNATURES, version="1.0", title="Shared and tissue-specific ageing signatures", module="aging",
        default_parameters=defaults(SIGNATURES),
        steps=(StepDef("signatures", step_signatures, description="Genes significant with age in several tissues versus one; correlation of fold changes between contexts"),),
        description="Compares age-associated genes across tissues and cell types from genomics.pseudobulk_de.",
        estimated_cost_units=0.3,
    ))
