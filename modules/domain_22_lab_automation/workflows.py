"""Workflow ``lab.optimizer_benchmark``: the campaign optimiser against random search on analytic functions."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json
from modules.domain_22_lab_automation import LIMITATIONS
from modules.domain_22_lab_automation.config import defaults

WORKFLOW_ID = "lab.optimizer_benchmark"
RESULT_TYPE = "lab_optimizer_benchmark"
DEFAULTS = defaults(WORKFLOW_ID)  # from config.yaml


def _functions(value: Any) -> list[str]:
    from modules.domain_22_lab_automation.optimizer import FUNCTIONS

    names = [x.strip() for x in (value.split(",") if isinstance(value, str) else value) if str(x).strip()]
    unknown = [n for n in names if n not in FUNCTIONS]
    if unknown or not names:
        raise ValueError(f"Unknown or missing test functions {unknown}; choose from {sorted(FUNCTIONS)}")
    return names


def step_benchmark(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_22_lab_automation.optimizer import benchmark

    budget, initial, repeats = int(ctx.param("budget")), int(ctx.param("initial_points")), int(ctx.param("repeats"))
    if not 2 <= initial <= budget or repeats < 1:
        raise ValueError("Need 2 <= initial_points <= budget and repeats >= 1.")
    result = benchmark(_functions(ctx.param("functions")), budget=budget, initial=initial, repeats=repeats, seed=int(ctx.param("seed")),
                       candidates=int(ctx.param("candidates")))
    verdicts = []
    for r in result["results"]:
        g, rnd = r["methods"]["gp_ei"]["final_regret_median"], r["methods"]["random"]["final_regret_median"]
        verdicts.append({"function": r["function"], "gp_ei_median_final_regret": g, "random_median_final_regret": rnd,
                         "gp_ei_better_in": f"{r['paired']['gp_ei_better']} of {r['paired']['repeats']} paired seeds",
                         "lower_median_regret": "gp_ei" if g < rnd else "random" if rnd < g else "tie"})
        ctx.log(f"{r['function']}: median final regret GP-EI {g:.4g}, random {rnd:.4g}")
    report = {"status": "completed_software_benchmark", "label": "Software test on analytic functions, not laboratory data.", **result,
              "verdicts": verdicts, "limitations": LIMITATIONS}
    path = write_json(ctx.workdir / "optimizer-benchmark.json", report)
    rows = [{"function": r["function"], "method": m, "evaluation": i + 1, "median_regret": v["median_curve"][i], "q25_regret": v["q25_curve"][i], "q75_regret": v["q75_curve"][i]}
            for r in result["results"] for m, v in r["methods"].items() for i in range(len(v["median_curve"]))]
    curves = write_csv(ctx.workdir / "regret-curves.csv", rows)
    passport = build_passport(
        inputs=[], outputs=[path, curves], configuration={k: ctx.param(k) for k in DEFAULTS}, random_seeds={"benchmark": int(ctx.param("seed"))},
        limitations=LIMITATIONS,
        establishes=["How the campaign optimiser (Latin hypercube start, GP with expected improvement) compares with random search, paired by seed, "
                     "on standard functions with known minima."],
        does_not_establish=["That it will find good conditions in a laboratory, where measurements are noisy, costly and constrained."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    summary = {"functions": [r["function"] for r in result["results"]], "verdicts": verdicts, "budget": budget, "repeats": repeats}
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary=summary, lineage={})
    return summary


def register() -> None:
    register_workflow(WorkflowDef(
        id=WORKFLOW_ID, version="1.0", title="Lab campaign optimiser against random search (analytic test functions)", module="lab",
        default_parameters=DEFAULTS,
        steps=(StepDef("benchmark", step_benchmark, description="Paired GP-EI and random-search runs per seed; regret curves; passport"),),
        description="Benchmarks the Bayesian optimiser used by lab campaigns on Branin and Hartmann-3. A software test, not lab data.",
        estimated_cost_units=1.0,
    ))
