"""Workflow ``genomics.pseudobulk_de``: donor-level differential expression with age in every tissue and cell type.

Reads the newest harmonised pseudobulk (Domain 01, verified against its run's passport) and, in every
tissue x cell-type context with enough donors at the baseline and contrast stages, tests the contrast
stage against the baseline with the moderated linear model in ``de.py``. Genes carry their GENCODE
biotype when the reference index is built, so non-coding genes are reported as such.
"""
from __future__ import annotations

import gzip
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext
from genesis_x_workflows.results import record_result, write_json
from modules.domain_03_omni_genome_x.config import defaults

WORKFLOW = "genomics.pseudobulk_de"
RESULT = "genomics_pseudobulk_de"
LIMITATIONS = [
    "Each donor contributes one profile per tissue and cell type; donors, not cells, are the replicates.",
    "Age is confounded with anything else that differs between the cohorts of mice at each age (for example housing and processing batch).",
    "Moderated statistics assume roughly normal log-CPM residuals; contexts with two donors in a stage have little power.",
    "In negative-binomial simulations with 4 and 2 donors the test was mildly liberal: about 5.5% of null p-values fell below 0.05, and the false discovery proportion averaged about 7% at a nominal 5% (test_expression.py).",
]


def _biotypes(session) -> dict[str, str]:
    from modules.domain_03_omni_genome_x.service import open_index

    opened = open_index(session)
    if not opened:
        return {}
    index, _ = opened
    try:
        return {r["gene_id"]: r["biotype"] for r in index.con.execute("SELECT gene_id, biotype FROM genes WHERE species = 'mouse'")}
    finally:
        index.close()


def volcano_sample(rows: list[dict[str, Any]], *, max_points: int, fdr: float, seed: int) -> list[list[Any]]:
    sig = [r for r in rows if r["fdr"] < fdr]
    rest = [r for r in rows if r["fdr"] >= fdr]
    rng = np.random.default_rng(seed)
    take = rng.choice(len(rest), size=min(len(rest), max(0, max_points - len(sig))), replace=False) if rest else []
    chosen = sig[:max_points] + [rest[i] for i in sorted(take)]
    return [[round(r["log2fc"], 3), round(-np.log10(max(r["p"], 1e-300)), 3), r["symbol"], int(r["fdr"] < fdr)] for r in chosen]


def step_de(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.service import harmonised_pseudobulk
    from modules.domain_03_omni_genome_x.de import pseudobulk_de

    with session_scope(ctx.factory) as session:
        loaded = harmonised_pseudobulk(session, ctx.param("pseudobulk_run_id") or None)
        biotype = _biotypes(session)
    if loaded is None:
        raise ReadinessError("No harmonised pseudobulk yet. Run: genesis-x run data.harmonised_pseudobulk")
    adata, ref = loaded
    obs = adata.obs
    baseline, contrast = ctx.param("baseline_stage"), ctx.param("contrast_stage")
    min_donors, fdr_cut = int(ctx.param("min_donors_per_stage")), float(ctx.param("fdr"))
    X = adata.X.toarray() if hasattr(adata.X, "toarray") else np.asarray(adata.X)
    gene_ids = adata.var_names.astype(str).to_numpy()
    symbols = adata.var["feature_name"].astype(str).to_numpy() if "feature_name" in adata.var.columns else gene_ids
    contexts, all_rows, skipped = [], [], []
    for (tissue, cell_type), part in obs.groupby(["tissue", "cell_type"], observed=True):
        stages = part["stage"].astype(str).tolist()
        nb, nc = stages.count(baseline), stages.count(contrast)
        key = f"{tissue}|{cell_type}"
        if nb < min_donors or nc < min_donors:
            skipped.append({"key": key, "tissue": tissue, "cell_type": cell_type, "reason": f"{nb} donors at {baseline} and {nc} at {contrast}; need {min_donors} each"})
            continue
        idx = np.flatnonzero(obs.index.isin(part.index))
        res = pseudobulk_de(X[idx], gene_ids, stages, baseline=baseline, contrast=contrast, sex=part["sex"].astype(str).tolist() if ctx.param("adjust_for_sex") else None,
                            min_cpm=float(ctx.param("min_cpm")))
        sym = dict(zip(gene_ids, symbols, strict=True))
        rows = [r | {"gene_id": r["gene"], "symbol": sym[r["gene"]], "biotype": biotype.get(r["gene"], "unknown")} for r in res["rows"]]
        sig = [r for r in rows if r["fdr"] < fdr_cut]
        bt: dict[str, int] = {}
        for r in sig:
            bt[r["biotype"]] = bt.get(r["biotype"], 0) + 1
        ranked = sorted(sig, key=lambda r: r["p"])
        contexts.append({
            "key": key, "tissue": tissue, "cell_type": cell_type, "cl_id": str(part["cl_id"].iloc[0]) or None, "n_donors": res["n_donors"],
            "donors_per_stage": res["donors_per_stage"], "design": res["design"], "n_tested": res["n_tested"], "prior_df": res["prior_df"],
            "up": sum(1 for r in sig if r["log2fc"] > 0), "down": sum(1 for r in sig if r["log2fc"] < 0), "biotypes_significant": bt,
            "top_up": [{k: r[k] for k in ("symbol", "gene_id", "log2fc", "fdr", "biotype")} for r in ranked if r["log2fc"] > 0][:25],
            "top_down": [{k: r[k] for k in ("symbol", "gene_id", "log2fc", "fdr", "biotype")} for r in ranked if r["log2fc"] < 0][:25],
            "volcano": volcano_sample(rows, max_points=int(ctx.param("volcano_points")), fdr=fdr_cut, seed=int(ctx.param("seed"))),
        })
        all_rows.extend({"context": key, **{k: r[k] for k in ("gene_id", "symbol", "biotype", "log2fc", "ave_log_cpm", "t", "p", "fdr")}} for r in rows)
        ctx.check_cancelled()
    if not contexts:
        raise ReadinessError("No tissue and cell type has enough donors at both stages.", details={"skipped": skipped[:20]})
    contexts.sort(key=lambda c: -(c["up"] + c["down"]))
    report = {"status": "completed_pseudobulk_de", "pseudobulk": ref, "baseline_stage": baseline, "contrast_stage": contrast, "fdr": fdr_cut,
              "contexts": contexts, "skipped": skipped, "n_contexts": len(contexts), "biotype_source": "reference index (GENCODE M39)" if biotype else None,
              "limitations": LIMITATIONS}
    path = write_json(ctx.workdir / "de-report.json", report)
    table = ctx.workdir / "de-results.csv.gz"
    with gzip.open(table, "wt", encoding="utf-8") as handle:
        handle.write("context,gene_id,symbol,biotype,log2fc,ave_log_cpm,t,p,fdr\n")
        for r in all_rows:
            handle.write(f"\"{r['context']}\",{r['gene_id']},{r['symbol']},{r['biotype']},{r['log2fc']:.5g},{r['ave_log_cpm']:.5g},{r['t']:.5g},{r['p']:.5g},{r['fdr']:.5g}\n")
    passport = build_passport(inputs=[], outputs=[path, table], configuration={k: ctx.param(k) for k in defaults(WORKFLOW)} | {"upstream": ref}, limitations=LIMITATIONS,
                              establishes=[f"Which genes differ between donors at {contrast} and {baseline} in each tissue and cell type, at a stated false discovery rate."],
                              does_not_establish=["That age causes the difference.", "That the difference holds in other cohorts."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_contexts": len(contexts), "significant_total": sum(c["up"] + c["down"] for c in contexts),
               "top_context": contexts[0]["key"], "top_context_significant": contexts[0]["up"] + contexts[0]["down"]}
    record_result(ctx, result_type=RESULT, path=path, summary=summary, lineage={"pseudobulk": ref})
    return summary
