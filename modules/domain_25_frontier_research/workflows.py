"""Domain 25 workflows: ``frontier.conformal_agex`` and ``frontier.horizon_review``."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_25_frontier_research.config import defaults

CONFORMAL = "frontier.conformal_agex"
HORIZON = "frontier.horizon_review"
CONFORMAL_RESULT = "frontier_conformal_agex"
HORIZON_RESULT = "frontier_horizon_review"
DATASET_INPUT = {"dataset_version_id": "Registered dataset version (H5AD with raw counts) to analyse."}


def step_quality_control(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_01_biological_data.workflows import step_dataset_qc

    return step_dataset_qc(ctx)


def step_conformal(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.errors import ReadinessError
    from genesis_x_data.ingestion import feature_names
    from modules.domain_01_biological_data.loading import load_anndata
    from modules.domain_02_age_x.evaluation import pseudobulk
    from modules.domain_25_frontier_research.conformal_agex import LIMITATIONS, evaluate, loo_probabilities

    adata, ref, data_path = load_anndata(ctx.factory, ctx.inputs["dataset_version_id"], (ctx.param("label_column"), ctx.param("group_column")))
    column = ctx.param("cell_type_column")
    if column not in adata.obs.columns:
        raise ReadinessError(f"Cell-type column '{column}' not found.")
    bulk = pseudobulk(adata.X, adata.obs[ctx.param("label_column")].astype(str).tolist(), adata.obs[ctx.param("group_column")].astype(str).tolist(),
                      adata.obs[column].astype(str).tolist(), cell_type=ctx.param("cell_type"))
    loo = loo_probabilities(bulk["profiles"], bulk["labels"], bulk["donors"], feature_names(adata, ctx.param("gene_column")),
                            max_features=int(ctx.param("max_features")), seed=int(ctx.param("seed")))
    alphas = [float(a) for a in ctx.param("alphas")]
    scores = [str(s) for s in ctx.param("scores")]
    result = evaluate(loo, alphas, scores)
    report = {"status": "completed_conformal_evaluation", "cell_type": ctx.param("cell_type"), "dataset_ref": ref, **result,
              "loo_predictions": loo["donors"], "limitations": LIMITATIONS}
    path = write_json(ctx.workdir / "conformal-report.json", report)
    rows = [{"score": r["score"], "alpha": r["alpha"], "donor_id": it["id"], "label": it["label"], "set": "|".join(it["set"]), "size": it["size"],
             "covered": it["covered"], "finite_threshold": it["finite"]} for r in result["runs"] for it in r["items"]]
    table = write_csv(ctx.workdir / "prediction-sets.csv", rows)
    passport = build_passport(
        inputs=[data_path], outputs=[path, table], configuration={k: ctx.param(k) for k in defaults(CONFORMAL)}, random_seeds={"model": int(ctx.param("seed"))},
        evaluation_splits=[{"design": "leave_one_donor_out", "donors": result["n_donors"]}], limitations=LIMITATIONS,
        establishes=["Which conformal prediction sets the donor-level classifier gives each held-out donor, and at which error rates a finite set is possible with this many donors."],
        does_not_establish=["Coverage on new donors or cohorts; nine donors give a very uncertain coverage estimate.", "Biological age."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_donors": result["n_donors"], "finite_threshold_alphas": result["finite_threshold_alphas"], "verdict": result["verdict"],
               "coverage": {f"{r['score']}@{r['alpha']}": r["empirical_coverage"] for r in result["runs"]}}
    record_result(ctx, result_type=CONFORMAL_RESULT, path=path, summary=summary, lineage={"dataset": ref})
    return summary


def step_horizon(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.storage.db import session_scope
    from modules.domain_25_frontier_research.horizon import REGISTER, gather, load_register, review

    entries = load_register()
    with session_scope(ctx.factory) as session:
        facts = gather(session)
    report = {"status": "completed_horizon_review", **review(entries, facts)}
    path = write_json(ctx.workdir / "horizon-review.json", report)
    passport = build_passport(inputs=[REGISTER], outputs=[path], configuration={}, limitations=report["limitations"],
                              establishes=["Each horizon entry's advance and kill criteria evaluated against the platform's records at the time of the run."],
                              does_not_establish=["Anything from outside literature.", "A decision: statuses change only when a person edits the register."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_entries": report["n_entries"], "flags": report["flags"]}
    record_result(ctx, result_type=HORIZON_RESULT, path=path, summary=summary, lineage={})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=CONFORMAL, version="1.0", title="Conformal prediction sets for AGE-X donors (cross-conformal, leave-one-donor-out)", module="frontier",
        required_inputs=DATASET_INPUT, default_parameters=defaults(CONFORMAL),
        steps=(StepDef("quality_control", step_quality_control, description="Read-only QC: columns, identifiers, counts, donors per class"),
               StepDef("conformal", step_conformal, depends_on=("quality_control",), description="Out-of-fold probabilities per donor, cross-conformal sets per alpha and score, passport")),
        description="Gives each held-out donor a conformal stage set and states at which error rates a finite set is possible with this many donors.",
        estimated_cost_units=1.0,
    ))
    register_workflow(WorkflowDef(
        id=HORIZON, version="1.0", title="Horizon register review: advance and kill criteria against the records", module="frontier",
        default_parameters=defaults(HORIZON),
        steps=(StepDef("review", step_horizon, description="Evaluate every entry's criteria; flag entries whose kill set triggered or advance set is met"),),
        description="A dated review of the frontier directions in modules/domain_25_frontier_research/horizon.yaml.",
        estimated_cost_units=0.1,
    ))
