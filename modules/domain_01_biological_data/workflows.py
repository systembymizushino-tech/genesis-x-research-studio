"""Domain 01 workflows.

``data.dataset_qc``          structure, labels, groups and counts of one registered H5AD (gate before analysis)
``data.single_cell_audit``   per-cell QC with outlier flags, doublet scores and batch-effect diagnostics
``data.compatibility``       metadata profiles of every registered H5AD, harmonised stages and cell types,
                             and pairwise requirements for pooling, replication and paired analysis
``data.harmonised_pseudobulk`` donor x tissue x cell-type pseudobulk across datasets on shared genes
``data.methylation_qc``      a GEO series-matrix methylation array: metadata, beta-value QC and a cached matrix
"""
from __future__ import annotations

from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_01_biological_data.config import defaults
from modules.domain_01_biological_data.loading import load_anndata, verified_dataset

RESULT_TYPE = "dataset_qc"
AUDIT = "data.single_cell_audit"
COMPAT = "data.compatibility"
PSEUDO = "data.harmonised_pseudobulk"
METH = "data.methylation_qc"
AUDIT_RESULT = "single_cell_audit"
COMPAT_RESULT = "dataset_compatibility"
PSEUDO_RESULT = "harmonised_pseudobulk"
METH_RESULT = "methylation_qc"
LIMITATIONS = ["Quality control checks structure and counts; it cannot detect mislabelled samples or batch effects."]
AUDIT_LIMITATIONS = [
    "Outlier flags use thresholds relative to each donor; a donor whose cells are all poor is not flagged.",
    "Doublet scores detect heterotypic doublets only (two different cell types); plate-based Smart-seq2 sorts single cells, so few are expected.",
    "Variance explained by a covariate is association within this dataset, not a cause; donor and age are inseparable when each donor has one age.",
]
DATASET_INPUT = {"dataset_version_id": "Registered dataset version (H5AD with raw counts) to analyse."}


def _config(ctx: StepContext, workflow: str) -> dict[str, Any]:
    return {k: ctx.param(k) for k in defaults(workflow)}


def step_dataset_qc(ctx: StepContext) -> dict[str, Any]:
    """Counts, labels, groups and genes checked; a failed dataset stops the workflow so nothing is trained on it."""
    from genesis_x_data.quality import run_anndata_qc

    adata, ref, data_path = load_anndata(ctx.factory, ctx.inputs["dataset_version_id"], (ctx.param("label_column"), ctx.param("group_column")))
    report = run_anndata_qc(adata, label_column=ctx.param("label_column"), group_column=ctx.param("group_column"),
                            cell_type_column=ctx.param("cell_type_column") if ctx.param("cell_type_column") in adata.obs.columns else None,
                            gene_column=ctx.param("gene_column"))
    path = write_json(ctx.workdir / "qc-report.json", report)
    passport = build_passport(inputs=[data_path], outputs=[path], configuration={k: ctx.param(k) for k in defaults("data.dataset_qc")}, limitations=LIMITATIONS,
                              establishes=["Whether the dataset has the structure an analysis needs (labels, biological units, genes, counts)."],
                              does_not_establish=["That the biology in the dataset is correct or representative."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    if report["status"] == "failed":
        raise ReadinessError("Dataset failed quality control; see qc-report.json.", details={"issues": report["issues"]})
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary={"status": report["status"], "issues": report["issues"], "warnings": report["warnings"]}, lineage={"dataset": ref})
    return {"qc_status": report["status"], "warnings": report["warnings"], "dataset": ref}


def _embedding_sample(scores: np.ndarray, keys: dict[str, np.ndarray], *, max_points: int, seed: int) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    n = scores.shape[0]
    idx = np.sort(rng.choice(n, size=min(n, max_points), replace=False))
    xyz = scores[idx, :3].astype(float)
    if xyz.shape[1] < 3:
        xyz = np.hstack([xyz, np.zeros((len(idx), 3 - xyz.shape[1]))])
    span = np.percentile(np.abs(xyz), 99, axis=0)
    span[span == 0] = 1
    xyz = np.clip(xyz / span, -1.3, 1.3)
    return {"n_total": int(n), "n_shown": int(len(idx)), "seed": seed, "points": [[round(float(v), 3) for v in p] for p in xyz],
            **{k: [v[i].item() if hasattr(v[i], "item") else v[i] for i in idx] for k, v in keys.items()}}


def step_audit(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.batch import conclusions, diagnose
    from modules.domain_01_biological_data.cellqc import cell_qc
    from modules.domain_01_biological_data.doublets import doublet_scores
    from modules.domain_01_biological_data.embedding import embed

    label, group, ctype = ctx.param("label_column"), ctx.param("group_column"), ctx.param("cell_type_column")
    adata, ref, data_path = load_anndata(ctx.factory, ctx.inputs["dataset_version_id"], (label, group))
    from genesis_x_data.ingestion import feature_names

    names = feature_names(adata, ctx.param("gene_column"))
    obs = adata.obs
    donors = obs[group].astype(str).to_numpy()
    labels = obs[label].astype(str).to_numpy()
    types = obs[ctype].astype(str).to_numpy() if ctype in obs.columns else None
    seed = int(ctx.param("seed"))
    ctx.log("cell metrics")
    qc = cell_qc(adata.X, names, donors, types, nmads=float(ctx.param("nmads")), min_cells=int(ctx.param("min_cells_per_donor")))
    ctx.check_cancelled()
    ctx.log("doublet scores")
    dbl = doublet_scores(adata.X, donors, expected_rate=float(ctx.param("expected_doublet_rate")), sim_ratio=float(ctx.param("sim_ratio")),
                         min_cells=int(ctx.param("min_cells_for_doublets")), seed=seed, min_separation=float(ctx.param("min_separation")))
    ctx.check_cancelled()
    ctx.log("embedding and batch diagnostics")
    emb = embed(adata.X, n_top=int(ctx.param("n_variable_genes")), n_components=int(ctx.param("n_pcs")), seed=seed)
    covariates = {label: labels}
    for extra in ctx.param("batch_covariates") or []:
        if extra in obs.columns and extra not in (label, group):
            covariates[extra] = obs[extra].astype(str).to_numpy()
    batch = diagnose(emb["scores"], emb["explained_variance_ratio"], donors=donors, covariates=covariates, cell_types=types,
                     depth=qc["_per_cell"]["total_counts"], min_cells=int(ctx.param("min_cells_per_cell_type")), k=int(ctx.param("k_neighbours")))
    batch["conclusions"] = conclusions(batch, label)
    keys = {"donor": donors, "label": labels, "outlier": qc["_per_cell"]["outlier"], "doublet_score": np.round(np.nan_to_num(dbl["_per_cell"]["score"], nan=-1), 4),
            "doublet": dbl["_per_cell"]["called"]}
    if types is not None:
        keys["cell_type"] = types
    for extra, values in covariates.items():
        if extra != label and len(set(values)) > 1:
            keys[extra] = values
    sample = _embedding_sample(emb["scores"], keys, max_points=int(ctx.param("max_points")), seed=seed)
    sample["explained_variance_ratio"] = [round(float(x), 4) for x in emb["explained_variance_ratio"][:10]]
    report = {
        "status": "completed_single_cell_audit", "dataset_ref": ref, "n_cells": int(adata.n_obs), "n_genes": int(adata.n_vars),
        "cell_qc": {k: v for k, v in qc.items() if not k.startswith("_")},
        "doublets": {k: v for k, v in dbl.items() if not k.startswith("_")},
        "batch": batch, "embedding": sample, "label_column": label, "group_column": group, "limitations": AUDIT_LIMITATIONS,
    }
    path = write_json(ctx.workdir / "audit-report.json", report)
    cells = [{"cell": str(obs.index[i]), "donor": donors[i], "label": labels[i], **({"cell_type": types[i]} if types is not None else {}),
              "total_counts": float(qc["_per_cell"]["total_counts"][i]), "n_genes": int(qc["_per_cell"]["n_genes"][i]), "outlier": bool(qc["_per_cell"]["outlier"][i]),
              "doublet_score": None if not np.isfinite(dbl["_per_cell"]["score"][i]) else round(float(dbl["_per_cell"]["score"][i]), 5), "doublet": bool(dbl["_per_cell"]["called"][i])}
             for i in range(adata.n_obs)]
    table = write_csv(ctx.workdir / "audit-cells.csv", cells)
    passport = build_passport(inputs=[data_path], outputs=[path, table], configuration=_config(ctx, AUDIT), random_seeds={"audit": seed}, limitations=AUDIT_LIMITATIONS,
                              establishes=["Per-cell quality flags, doublet scores and how strongly expression structure follows donor, age and other covariates in this dataset."],
                              does_not_establish=["That flagged cells are bad or unflagged cells good.", "Whether a donor effect is technical or biological."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_cells": report["n_cells"], "flagged": qc["flagged"]["any"], "doublets_called": dbl["n_called"], "donors_scored_for_doublets": dbl["donors_scored"],
               "donor_r2": batch["overall"]["donor"]["weighted_r2"], "label_r2": batch["overall"][label]["weighted_r2"],
               "label_nested_in_donor": batch["confounding"]["nested_in_donor"].get(label)}
    record_result(ctx, result_type=AUDIT_RESULT, path=path, summary=summary, lineage={"dataset": ref})
    return summary


def _h5ad_versions(session) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from genesis_x_core.storage.orm import Dataset, DatasetVersion

    rows = session.execute(select(DatasetVersion, Dataset).join(Dataset, Dataset.id == DatasetVersion.dataset_id).order_by(Dataset.name, DatasetVersion.created_at)).all()
    return [{"version_id": v.id, "dataset": d.name, "version": v.version, "uri": v.uri, "permitted_uses": list(d.permitted_uses or []), "license": d.license}
            for v, d in rows if str(v.uri).endswith(".h5ad")]


def _cell_ontology(session) -> tuple[dict[str, str] | None, dict[str, Any] | None]:
    from sqlalchemy import select

    from genesis_x_core.storage.orm import Dataset, DatasetVersion
    from genesis_x_data.registry import resolve_version_path
    from modules.domain_01_biological_data.harmonise import load_cell_ontology

    row = session.execute(select(DatasetVersion).join(Dataset, Dataset.id == DatasetVersion.dataset_id).where(Dataset.name == "cell_ontology")
                          .order_by(DatasetVersion.created_at.desc())).scalars().first()
    if row is None:
        return None, None
    path = resolve_version_path(row)
    if not path.is_file():
        return None, None
    return load_cell_ontology(path), {"dataset_version_id": row.id, "uri": row.uri}


def step_compatibility(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.storage.db import session_scope
    from modules.domain_01_biological_data.harmonise import compare, map_cell_types, profile_h5ad

    with session_scope(ctx.factory) as session:
        versions = _h5ad_versions(session)
        ontology, ontology_ref = _cell_ontology(session)
    selected = [v for v in versions if not ctx.param("datasets") or v["dataset"] in ctx.param("datasets")]
    if len(selected) < 1:
        raise ReadinessError("No registered H5AD dataset versions to profile.")
    profiles, inputs = [], []
    for v in selected:
        path, ref = verified_dataset(ctx.factory, v["version_id"])
        inputs.append(path)
        p = profile_h5ad(path, label_column=ctx.param("label_column"), group_column=ctx.param("group_column"), cell_type_column=ctx.param("cell_type_column"))
        p.update({"key": v["version_id"], "dataset": v["dataset"], "version": v["version"], "uri": v["uri"], "permitted_uses": v["permitted_uses"], "license": v["license"],
                  "cell_type_map": map_cell_types(p["cell_types"], ontology)})
        profiles.append(p)
        ctx.check_cancelled()
    pairs = []
    for i, a in enumerate(profiles):
        for b in profiles[i + 1:]:
            pairs.append({"a": a["key"], "b": b["key"], **compare(a, b, min_gene_overlap=float(ctx.param("min_gene_overlap")))})
    stage_table = {}
    for p in profiles:
        for s in p["stages"]:
            stage_table.setdefault(s["source"], s)
    report = {
        "status": "completed_compatibility", "cell_ontology": ontology_ref,
        "datasets": [{k: v for k, v in p.items() if k != "feature_ids"} | {"n_feature_ids": len(p["feature_ids"])} for p in profiles],
        "stage_harmonisation": sorted(stage_table.values(), key=lambda s: (s["months"] is None, s["months"] or 0, s["source"])),
        "pairs": pairs,
        "limitations": ["Profiles read metadata only; compatible metadata does not mean comparable biology or processing.",
                        "Cell types map to the Cell Ontology by exact name or synonym only; unmapped labels are listed, not guessed."],
    }
    path = write_json(ctx.workdir / "compatibility-report.json", report)
    passport = build_passport(inputs=inputs, outputs=[path], configuration=_config(ctx, COMPAT), limitations=report["limitations"],
                              establishes=["Which registered datasets meet the stated requirements for pooling, independent replication and paired cross-tissue analysis."],
                              does_not_establish=["That pooled or replicated results will agree."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_datasets": len(profiles), "n_pairs": len(pairs), "replication_ready_pairs": sum(1 for p in pairs if p["uses"]["independent_replication"]["ok"]),
               "paired_ready_pairs": sum(1 for p in pairs if p["uses"]["paired_cross_tissue"]["ok"])}
    record_result(ctx, result_type=COMPAT_RESULT, path=path, summary=summary, lineage={"datasets": [p["key"] for p in profiles]})
    return summary


def step_pseudobulk(ctx: StepContext) -> dict[str, Any]:
    import anndata as ad
    import pandas as pd
    from scipy import sparse

    from genesis_x_core.storage.db import session_scope
    from modules.domain_01_biological_data.harmonise import map_cell_types, parse_stage

    with session_scope(ctx.factory) as session:
        versions = _h5ad_versions(session)
        ontology, _ = _cell_ontology(session)
    selected = [v for v in versions if not ctx.param("datasets") or v["dataset"] in ctx.param("datasets")]
    if not selected:
        raise ReadinessError("No registered H5AD dataset versions selected.")
    label, group, ctype, tissue_col = ctx.param("label_column"), ctx.param("group_column"), ctx.param("cell_type_column"), ctx.param("tissue_column")
    min_cells = int(ctx.param("min_cells"))
    loaded, gene_sets = [], []
    for v in selected:
        adata, ref, path = load_anndata(ctx.factory, v["version_id"], (label, group, ctype))
        ids = adata.var[ctx.param("id_column")].astype(str).to_numpy() if ctx.param("id_column") in adata.var.columns else adata.var_names.astype(str).to_numpy()
        loaded.append((v, adata, ref, path, ids))
        gene_sets.append(set(ids))
    shared = sorted(set.intersection(*gene_sets))
    if len(shared) < int(ctx.param("min_shared_genes")):
        raise ReadinessError(f"Only {len(shared)} genes are shared by the selected datasets; refusing to pool on so few.")
    rows, mats, inputs = [], [], []
    symbol_of: dict[str, str] = {}
    for v, adata, ref, path, ids in loaded:
        inputs.append(path)
        pos = {g: i for i, g in enumerate(ids)}
        col = np.asarray([pos[g] for g in shared])
        names = adata.var[ctx.param("gene_column")].astype(str).to_numpy() if ctx.param("gene_column") in adata.var.columns else ids
        for g, i in zip(shared, col, strict=True):
            symbol_of.setdefault(g, str(names[i]))
        obs = adata.obs
        tissues = obs[tissue_col].astype(str).to_numpy() if tissue_col in obs.columns else np.asarray([v["dataset"]] * adata.n_obs)
        key = pd.DataFrame({"donor": obs[group].astype(str).to_numpy(), "stage": obs[label].astype(str).to_numpy(), "cell_type": obs[ctype].astype(str).to_numpy(),
                            "tissue": tissues, "sex": obs["sex"].astype(str).to_numpy() if "sex" in obs.columns else "unknown"})
        X = adata.X.tocsr() if sparse.issparse(adata.X) else sparse.csr_matrix(adata.X)
        cl = {m["label"]: m["cl_id"] for m in map_cell_types(key["cell_type"], ontology)}
        for (donor, stage, cell_type, tissue, sex), part in key.groupby(["donor", "stage", "cell_type", "tissue", "sex"], observed=True):
            if len(part) < min_cells:
                continue
            summed = np.asarray(X[part.index.to_numpy()][:, col].sum(axis=0)).ravel()
            parsed = parse_stage(stage)
            rows.append({"dataset": v["dataset"], "dataset_version_id": v["version_id"], "tissue": tissue, "cell_type": cell_type, "cl_id": cl.get(cell_type),
                         "donor_id": donor, "sex": sex, "stage_source": stage, "stage_months": parsed["months"], "stage": parsed["canonical"], "n_cells": int(len(part))})
            mats.append(summed.astype(np.float32))
        ctx.check_cancelled()
    if not rows:
        raise ReadinessError(f"No donor x tissue x cell type group has {min_cells} cells or more.")
    obs = pd.DataFrame(rows)
    obs.index = [f"pb{i}" for i in range(len(obs))]
    for column in ("cl_id", "stage"):
        obs[column] = obs[column].fillna("").astype(str)
    obs["stage_months"] = obs["stage_months"].astype(float)
    var = pd.DataFrame({"feature_name": [symbol_of[g] for g in shared]}, index=shared)
    out = ad.AnnData(X=sparse.csr_matrix(np.vstack(mats)), obs=obs, var=var)
    h5 = ctx.workdir / "harmonised-pseudobulk.h5ad"
    out.write_h5ad(h5, compression="gzip")
    groups = obs.groupby(["tissue", "cell_type"]).agg(profiles=("donor_id", "size"), donors=("donor_id", "nunique"), stages=("stage", "nunique")).reset_index()
    report = {
        "status": "completed_harmonised_pseudobulk", "datasets": [{"dataset": v["dataset"], "dataset_version_id": v["version_id"], "version": v["version"]} for v, *_ in loaded],
        "n_profiles": int(len(obs)), "n_genes_shared": len(shared), "min_cells": min_cells,
        "stages": sorted({(r["stage"], r["stage_months"]) for r in rows if r["stage"]}, key=lambda t: t[1] or 0),
        "groups": groups.to_dict(orient="records"), "profiles": obs.drop(columns=["dataset_version_id"]).to_dict(orient="records"),
        "unmapped_cell_types": sorted({r["cell_type"] for r in rows if not r["cl_id"]}),
        "limitations": ["Raw counts are summed per donor, tissue and cell type; no normalisation or batch correction is applied.",
                        "Genes are matched by Ensembl id; genes absent from any dataset are dropped."],
    }
    report["stages"] = [{"stage": s, "months": m} for s, m in report["stages"]]
    path = write_json(ctx.workdir / "pseudobulk-report.json", report)
    passport = build_passport(inputs=inputs, outputs=[path, h5], configuration=_config(ctx, PSEUDO), limitations=report["limitations"],
                              establishes=["A donor-level matrix across tissues and cell types on shared genes, with harmonised stages and Cell Ontology ids."],
                              does_not_establish=["That profiles from different datasets are technically comparable."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_profiles": report["n_profiles"], "n_genes_shared": len(shared), "tissues": sorted(obs.tissue.unique().tolist())}
    record_result(ctx, result_type=PSEUDO_RESULT, path=path, summary=summary, lineage={"datasets": [v["version_id"] for v, *_ in loaded]})
    return summary


def step_methylation(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.methylation import cache, methylation_qc, read_series_matrix

    path, ref = verified_dataset(ctx.factory, ctx.inputs["dataset_version_id"])
    if not str(path).endswith((".txt.gz", ".gz")):
        raise ReadinessError("data.methylation_qc reads GEO series-matrix files (.txt.gz).")
    ctx.log("reading series matrix")
    parsed = read_series_matrix(path, max_probes=ctx.param("max_probes"))
    qc = methylation_qc(parsed, max_probe_missing=float(ctx.param("max_probe_missing")), max_sample_missing=float(ctx.param("max_sample_missing")))
    files = cache(parsed, ctx.workdir / "matrix")
    from genesis_x_provenance.core import sha256_file

    matrix_sha = {name: sha256_file(ctx.workdir / "matrix" / name) for name in ("beta.npy", "probes.json", "samples.json")}
    report = {"status": "completed_methylation_qc", "qc_status": qc.pop("status"), "dataset_ref": ref, "series": {k: parsed["series"].get(k) for k in ("title", "geo_accession", "platform_id", "summary") if parsed["series"].get(k)},
              **qc, "cache": {"folder": "matrix", "sha256_of_source": ref["sha256"], "sha256": matrix_sha},
              "limitations": ["Beta values are used as published by the submitters; no normalisation, probe filtering by annotation or cell-composition adjustment is applied here.",
                              "Contact fields in the series matrix are dropped and never stored."]}
    out = write_json(ctx.workdir / "methylation-qc.json", report)
    passport = build_passport(inputs=[path], outputs=[out], configuration=_config(ctx, METH), limitations=report["limitations"],
                              establishes=["Whether the methylation matrix is complete and well-formed, and what its samples are."],
                              does_not_establish=["That the array data are free of batch effects."], workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    if report["qc_status"] == "failed":
        raise ReadinessError("Methylation matrix failed quality control; see methylation-qc.json.", details={"issues": report["issues"]})
    summary = {"n_samples": report["n_samples"], "n_probes": report["n_probes"], "qc_status": report["qc_status"], "age_column": report["age_column"], "cache": files["beta"].rsplit("/", 2)[-2]}
    record_result(ctx, result_type=METH_RESULT, path=out, summary=summary, lineage={"dataset": ref})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id="data.dataset_qc", version="1.0", title="Dataset quality control (AnnData)", module="data",
        required_inputs={"dataset_version_id": "Registered dataset version to check."},
        default_parameters=defaults("data.dataset_qc"),
        steps=(StepDef("quality_control", step_dataset_qc),),
        description="Checks a registered H5AD before any domain analyses it: counts, label and group columns, genes, cell types.",
    ))
    register_workflow(WorkflowDef(
        id=AUDIT, version="1.0", title="Single-cell audit: cell QC, doublets and batch effects", module="data",
        required_inputs=DATASET_INPUT, default_parameters=defaults(AUDIT),
        steps=(StepDef("quality_control", step_dataset_qc, description="Read-only structure QC (stops the run on failure)"),
               StepDef("audit", step_audit, depends_on=("quality_control",), description="Per-cell metrics and MAD outliers by donor, doublet scores by donor, PCA batch diagnostics, passport")),
        description="Flags low-quality cells and likely doublets, and measures how much expression structure follows donor, age, sex and depth.",
        estimated_cost_units=2.0,
    ))
    register_workflow(WorkflowDef(
        id=COMPAT, version="1.0", title="Dataset compatibility: harmonised metadata and requirements per use", module="data",
        default_parameters=defaults(COMPAT),
        steps=(StepDef("profile", step_compatibility, description="Profile every registered H5AD from metadata; check pairs for pooling, replication and paired analysis"),),
        description="Says which registered single-cell datasets can be pooled, used to replicate each other, or paired by donor, and why not.",
        estimated_cost_units=0.5,
    ))
    register_workflow(WorkflowDef(
        id=PSEUDO, version="1.0", title="Harmonised pseudobulk across datasets", module="data",
        default_parameters=defaults(PSEUDO),
        steps=(StepDef("pseudobulk", step_pseudobulk, description="Sum raw counts per donor, tissue and cell type on shared Ensembl genes; harmonise stages and cell types"),),
        description="Builds one donor-level matrix across registered single-cell datasets for cross-tissue analysis.",
        estimated_cost_units=2.0,
    ))
    register_workflow(WorkflowDef(
        id=METH, version="1.0", title="DNA methylation array: metadata and beta-value QC", module="data",
        required_inputs={"dataset_version_id": "Registered GEO series-matrix file (.txt.gz) of a methylation array."},
        default_parameters=defaults(METH),
        steps=(StepDef("methylation_qc", step_methylation, description="Parse samples and beta values, check ranges and missingness, cache the matrix"),),
        description="Reads a GEO methylation series matrix, checks it and caches the beta matrix for the methylation clock.",
        estimated_cost_units=2.0,
    ))
