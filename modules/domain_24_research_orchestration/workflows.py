"""Workflow ``portfolio.review``: a dated decision board with a reproducibility passport."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_24_research_orchestration.config import defaults, settings

WORKFLOW_ID = "portfolio.review"
RESULT_TYPE = "portfolio_review"


def step_review(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_core.storage.db import session_scope
    from modules.domain_24_research_orchestration.portfolio import review

    policy = settings()["portfolio"]
    with session_scope(ctx.factory) as session:
        report = {"status": "completed_portfolio_review", **review(session, policy)}
    path = write_json(ctx.workdir / "portfolio-review.json", report)
    rows = [{"order": i + 1, "lane": it["lane"], "title": it["title"], "metric": it["metric"], "unit": it["unit"], "action": it["action"]}
            for i, it in enumerate(it for lane in report["lanes"] for it in lane["items"])]
    table = write_csv(ctx.workdir / "decision-board.csv", rows)
    passport = build_passport(
        inputs=[], outputs=[path, table], configuration={"policy": policy}, limitations=report["limitations"],
        establishes=["What the platform's records showed at the time of the run, laid out as lanes with each item's own measure and records."],
        does_not_establish=["A single optimal order across lanes; the order between lanes is a stated policy.", "What any experiment or dataset would find."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    head = report["headline"]
    summary = {"headline": None if head is None else {"lane": head["lane"], "title": head["title"]}, "items": {l["id"]: len(l["items"]) for l in report["lanes"]}}
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary=summary, lineage={})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW_ID, version="1.0", title="Research Portfolio review: where the next unit of effort should go", module="portfolio",
        default_parameters=defaults(WORKFLOW_ID),
        steps=(StepDef("review", step_review, description="Gather decisions, integrity, experiments, evidence gaps and data; order by policy; passport"),),
        description="A dated decision board: what waits on people, what no longer verifies, which experiments teach most per cost, which evidence gaps block most candidates, which data would serve most domains.",
        estimated_cost_units=0.2,
    ))
