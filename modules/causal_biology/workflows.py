"""Workflow ``causal.falsification_battery``: pre-register, run and report the falsification tests on AGE-X."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.causal_biology import LIMITATIONS
from modules.causal_biology import falsification as F

RESULT_TYPE = "falsification_report"
TEST_ORDER = ["label_permutation_accuracy", "label_permutation_stability", "matched_random_gene_sets", "sex_confounding", "composition_baseline", "independent_replication"]

DEFAULTS = {
    "label_column": "development_stage", "group_column": "donor_id", "gene_column": "feature_name", "cell_type_column": "cell_type", "cell_type": "hepatocyte",
    "sex_column": "sex", "max_features": 500, "seed": 42, "max_exact": 2000, "n_random": 999, "n_gene_sets": 200, "n_jobs": -1,
    "replication_dataset_version_id": "",
}


def _jobs(ctx: StepContext) -> int:
    n = int(ctx.param("n_jobs"))
    return max(1, os.cpu_count() or 1) if n < 1 else n


def _load_version(ctx: StepContext, version_id: str) -> tuple[Any, dict[str, Any], Path]:
    from genesis_x_data.ingestion import open_h5ad_readonly
    from genesis_x_data.registry import get_version, resolve_version_path, verify_checksum

    with session_scope(ctx.factory) as session:
        version = get_version(session, version_id)
        check = verify_checksum(version)
        if version.checksum_sha256 and not check.get("verified"):
            raise ReadinessError("Dataset file does not match its registered checksum; refusing to analyse it.", details=check)
        path = resolve_version_path(version)
        ref = {"dataset_version_id": version.id, "dataset_id": version.dataset_id, "version": version.version, "uri": version.uri, "sha256": version.checksum_sha256}
    adata, _description = open_h5ad_readonly(path)
    for column in (ctx.param("label_column"), ctx.param("group_column"), ctx.param("cell_type_column")):
        if column not in adata.obs.columns:
            raise ReadinessError(f"Column '{column}' not found in obs of {ref['uri']}.")
    return adata, ref, path


def _pseudobulk(ctx: StepContext, adata: Any) -> tuple[dict[str, Any], list[str]]:
    from genesis_x_data.ingestion import feature_names
    from modules.aging.age_x.evaluation import pseudobulk

    obs = adata.obs
    bulk = pseudobulk(adata.X, obs[ctx.param("label_column")].astype(str).tolist(), obs[ctx.param("group_column")].astype(str).tolist(),
                      obs[ctx.param("cell_type_column")].astype(str).tolist(), cell_type=ctx.param("cell_type"))
    return bulk, feature_names(adata, ctx.param("gene_column"))


def step_preregister(ctx: StepContext) -> dict[str, Any]:
    configuration = {"inputs": ctx.inputs, "parameters": {k: ctx.param(k) for k in DEFAULTS}, "workflow": "causal.falsification_battery@1.0"}
    record = F.preregister(TEST_ORDER, configuration)
    write_json(ctx.workdir / "preregistration.json", record)
    ctx.log(f"Pre-registered {len(TEST_ORDER)} tests, sha256 {record['sha256'][:16]}")
    return {"sha256": record["sha256"], "tests": TEST_ORDER}


def step_run_tests(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.harmonization import normalize_gene_names
    from modules.aging.age_x.model import log1p_cpm

    adata, ref, data_path = _load_version(ctx, ctx.inputs["dataset_version_id"])
    bulk, names = _pseudobulk(ctx, adata)
    seed = int(ctx.param("seed"))
    max_features = int(ctx.param("max_features"))
    jobs = _jobs(ctx)
    results: dict[str, dict[str, Any]] = {}

    perm = F.permutation_tests(bulk["profiles"], bulk["labels"], bulk["donors"], names, max_features=max_features, seed=seed,
                               max_exact=int(ctx.param("max_exact")), n_random=int(ctx.param("n_random")), n_jobs=jobs)
    for test in perm["tests"]:
        results[test["id"]] = test
    ctx.log(f"Permutation tests: {perm['n_assignments']} assignments ({'exact' if perm['exact'] else 'Monte Carlo'})")
    ctx.check_cancelled()

    # Enrichment against expression-matched random sets, over the genes detected in this cell type.
    from modules.genomics.omni_genome_x.service import open_index

    with session_scope(ctx.factory) as session:
        opened = open_index(session)
    if opened is None:
        results["matched_random_gene_sets"] = F.not_run("matched_random_gene_sets", "no genome reference index (run genomics.build_reference_index).")
    elif not perm["observed_every_fold_genes"]:
        results["matched_random_gene_sets"] = F.not_run("matched_random_gene_sets", "no gene was selected in every fold.")
    else:
        detected = bulk["profiles"].sum(axis=0) > 0
        mean_expr = np.asarray(log1p_cpm(bulk["profiles"])).mean(axis=0)
        upper = [n.upper() for n in normalize_gene_names(names)]
        expression: dict[str, float] = {}
        for i in np.flatnonzero(detected):
            expression.setdefault(upper[i], float(mean_expr[i]))
        sets = opened[0].gene_sets("go_bp", "mouse")
        hits = [g.upper() for g in perm["observed_every_fold_genes"]]
        results["matched_random_gene_sets"] = F.enrichment_null_test(hits, expression, sets, n_sets=int(ctx.param("n_gene_sets")), seed=seed, n_jobs=jobs)
    ctx.check_cancelled()

    obs = adata.obs
    group_col, label_col = ctx.param("group_column"), ctx.param("label_column")
    donor_label = {str(d): str(lab) for d, lab in zip(bulk["donors"], bulk["labels"], strict=True)}
    sex_col = ctx.param("sex_column")
    if sex_col in obs.columns:
        donor_sex = obs.groupby(obs[group_col].astype(str), observed=True)[sex_col].agg(lambda s: str(s.astype(str).mode().iloc[0])).to_dict()
        results["sex_confounding"] = F.sex_confounding({str(k): v for k, v in donor_sex.items()}, donor_label)
    else:
        results["sex_confounding"] = F.not_run("sex_confounding", f"the dataset has no '{sex_col}' column.")

    results["composition_baseline"] = F.composition_baseline(obs[ctx.param("cell_type_column")].astype(str).tolist(), obs[group_col].astype(str).tolist(),
                                                           obs[label_col].astype(str).tolist(), expression_accuracy=perm["observed_accuracy"], seed=seed)

    replication_ref = None
    rep_id = ctx.param("replication_dataset_version_id")
    if rep_id:
        rep_adata, replication_ref, _ = _load_version(ctx, rep_id)
        rep_bulk, rep_names = _pseudobulk(ctx, rep_adata)
        overlap = set(rep_bulk["donors"]) & set(bulk["donors"])
        if overlap:
            results["independent_replication"] = F.not_run("independent_replication", f"the replication dataset shares donors with the primary one ({', '.join(sorted(overlap))}).")
        else:
            results["independent_replication"] = F.replication_test(bulk["profiles"], bulk["labels"], names, rep_bulk["profiles"], rep_bulk["labels"], rep_names,
                                                                    max_features=max_features, seed=seed)
    else:
        results["independent_replication"] = F.not_run("independent_replication", "no independent cohort is registered yet. Register one and pass replication_dataset_version_id.")

    out = {"tests": results, "every_fold_genes": perm["observed_every_fold_genes"], "observed_accuracy": perm["observed_accuracy"],
           "n_donors": len(bulk["donors"]), "donors": bulk["table"], "dataset_ref": ref, "replication_ref": replication_ref, "data_path": str(data_path)}
    (ctx.workdir / "tests.json").write_text(json.dumps(out, default=str), encoding="utf-8")
    write_csv(ctx.workdir / "permutation-null.csv", [{"assignment": i, "accuracy": a, "every_fold_genes": e}
                                                     for i, (a, e) in enumerate(zip(perm["null"]["accuracy"], perm["null"]["every_fold_genes"], strict=True))])
    return {"verdicts": {k: v["verdict"] for k, v in results.items()}}


def step_report(ctx: StepContext) -> dict[str, Any]:
    raw = json.loads((ctx.workdir / "tests.json").read_text(encoding="utf-8"))
    prereg = ctx.upstream["preregister"]
    tests = [F.with_spec(raw["tests"][t]) for t in TEST_ORDER]
    counts = {v: sum(t["verdict"] == v for t in tests) for v in (F.SURVIVED, F.FALSIFIED, F.NOT_RUN)}
    establishes = [f"{t['title']}: survived ({t['result']})" for t in tests if t["verdict"] == F.SURVIVED]
    falsified = [f"{t['title']}: {t['result']}" for t in tests if t["verdict"] == F.FALSIFIED]
    report = {
        "status": "completed_falsification_battery", "preregistration_sha256": prereg["sha256"], "cell_type": ctx.param("cell_type"),
        "dataset_ref": raw["dataset_ref"], "replication_ref": raw["replication_ref"], "n_donors": raw["n_donors"], "donors": raw["donors"],
        "observed_accuracy": raw["observed_accuracy"], "every_fold_genes": raw["every_fold_genes"], "counts": counts, "tests": tests,
        "limitations": LIMITATIONS,
    }
    paths = [write_json(ctx.workdir / "falsification-report.json", report), ctx.workdir / "permutation-null.csv", ctx.workdir / "preregistration.json"]
    passport = build_passport(
        inputs=[Path(raw["data_path"])], outputs=paths, configuration={k: ctx.param(k) for k in DEFAULTS} | {"preregistration_sha256": prereg["sha256"]},
        random_seeds={"permutations": int(ctx.param("seed")), "gene_sets": int(ctx.param("seed"))}, limitations=LIMITATIONS,
        establishes=establishes, does_not_establish=[*falsified, "Causality: none of these tests can show that a gene or pathway causes ageing."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type=RESULT_TYPE, path=paths[0], summary={"counts": counts, "tests": {t["id"]: t["verdict"] for t in tests}, "preregistration_sha256": prereg["sha256"]},
                  lineage={"dataset": raw["dataset_ref"], "replication": raw["replication_ref"]})
    return {"counts": counts}


def register() -> None:
    register_workflow(WorkflowDef(
        id="causal.falsification_battery", version="1.0", title="Scientific Falsification Engine: pre-registered tests of AGE-X's findings", module="causal",
        required_inputs={"dataset_version_id": "Registered single-cell dataset (H5AD, raw counts) that AGE-X was built on."},
        default_parameters=DEFAULTS,
        steps=(StepDef("preregister", step_preregister, description="Freeze tests and settings; hash them before computing anything"),
               StepDef("run_tests", step_run_tests, depends_on=("preregister",), description="Permutation nulls, matched random gene sets, confounder checks, replication"),
               StepDef("report", step_report, depends_on=("run_tests",), description="Verdicts, passport with what is and is not established")),
        description="Exact label-permutation tests of accuracy and gene stability, expression-matched random gene sets, sex and composition confounding, independent replication.",
        estimated_cost_units=20.0,
    ))
