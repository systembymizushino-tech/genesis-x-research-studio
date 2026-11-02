"""Workflow ``readiness.assess``: a dated, reproducible snapshot of every candidate's readiness."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_23_manufacturing.config import defaults

WORKFLOW_ID = "readiness.assess"
RESULT_TYPE = "candidate_readiness_report"
DEFAULTS = defaults(WORKFLOW_ID)  # from config.yaml


def step_assess(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.storage.db import session_scope
    from modules.domain_23_manufacturing.readiness import assess, gather

    with session_scope(ctx.factory) as session:
        candidates, shared, sources = gather(session)
    if not candidates:
        raise ValueError("No candidates: run aging.gene_stability_audit (and experiments.value_ranking) first.")
    shared["power_threshold"] = float(ctx.param("powered_experiment_threshold"))
    report = {"status": "completed_readiness_assessment", **assess(candidates, shared), "sources": sources}
    path = write_json(ctx.workdir / "readiness-report.json", report)
    rows = [{"symbol": r["symbol"], "level": r["level"], "level_title": r["level_title"], "blocker": r["blocker"], "blocker_status": r["blocker_status"],
             **{c["id"]: c["status"] for c in r["criteria"]}} for r in report["candidates"]]
    table = write_csv(ctx.workdir / "readiness.csv", rows)
    passport = build_passport(
        inputs=[], outputs=[path, table], configuration={k: ctx.param(k) for k in DEFAULTS}, limitations=report["limitations"],
        establishes=["Which readiness criteria each candidate meets, from the platform's records at the time of the run, with the record behind every status."],
        does_not_establish=["A probability of success or a regulatory grade.", "Anything about criteria whose domain is not built (shown as no source)."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"n_candidates": report["n_candidates"], "levels": report["levels"], "blockers": report["blockers"], "highest_leverage": report["highest_leverage"]}
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary=summary, lineage={"sources": sources})
    ctx.log(f"{report['n_candidates']} candidates; levels {report['levels']}")
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW_ID, version="1.0", title="Candidate-to-Development Readiness: every candidate scored against the readiness ladder", module="readiness",
        default_parameters=DEFAULTS,
        steps=(StepDef("assess", step_assess, description="Gather linked evidence, score each rung, find blockers and levers, passport"),),
        description="Snapshots each candidate's readiness level from AGE-X stability, falsification, annotations, Hetionet, experiments, plate protocols and claims.",
        estimated_cost_units=0.5,
    ))
