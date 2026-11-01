"""Workflow ``experiments.value_ranking``: rank candidate experiments by expected information per cost."""
from __future__ import annotations

from collections import Counter
from typing import Any

from genesis_x_core.errors import ReadinessError
from genesis_x_core.storage.db import session_scope
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from genesis_x_workflows.results import record_result, write_csv, write_json

RESULT_TYPE = "experiment_value_ranking"
LIMITATIONS = [
    "Effect sizes come from a few pseudobulked donors and are biased upward (the genes were chosen because they differed); plans assume the lower confidence bound, capped, so real power may still differ.",
    "Priors are set from the falsification verdicts by a stated rule, not elicited from experts.",
    "Costs are planning weights relative to one qPCR sample, not prices.",
    "Expected information is about the stated claim only; an experiment can be valuable for reasons this ranking does not capture.",
]
DEFAULTS = {"label_column": "development_stage", "group_column": "donor_id", "gene_column": "feature_name", "cell_type_column": "cell_type", "cell_type": "hepatocyte",
            "young_label": "3 month-old stage", "old_label": "20 month-old stage and over", "top_genes": 15}


def _priors(ctx: StepContext) -> tuple[dict[str, Any], float | None]:
    from modules.causal_biology.service import report

    with session_scope(ctx.factory) as session:
        rep = report(session)
    if rep is None:
        return {"genes": (0.5, "No falsification report: no prior evidence either way."), "replication": (0.5, "No falsification report: no prior evidence either way.")}, None
    verdict = {t["id"]: t["verdict"] for t in rep["tests"]}
    genes = (0.35, "The falsification engine found the every-fold gene list no better than shuffled labels.") if verdict.get("label_permutation_stability") == "falsified" else \
        (0.6, "The every-fold gene list beat shuffled labels in the falsification engine.") if verdict.get("label_permutation_stability") == "survived" else (0.5, "Gene stability was not tested.")
    acc = verdict.get("label_permutation_accuracy")
    rep_prior = (0.7, "The classifier's accuracy survived the exact permutation test.") if acc == "survived" else \
        (0.3, "The classifier's accuracy did not beat shuffled labels.") if acc == "falsified" else (0.5, "Accuracy was not tested.")
    return {"genes": genes, "replication": rep_prior}, rep.get("observed_accuracy")


def _apply_learning(ctx: StepContext, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Closed loop: a candidate already tested in a concluded experiment starts from that experiment's posterior."""
    from modules.experimental_science.service import concluded_beliefs
    from modules.experimental_science.value import evaluate

    with session_scope(ctx.factory) as session:
        beliefs = concluded_beliefs(session)
    out = []
    for c in candidates:
        b = beliefs.get(c["id"])
        if b:
            prior = min(max(b["posterior"], 1e-6), 1 - 1e-6)
            c = c | evaluate(prior=prior, power=c["power"], alpha=c["alpha"], cost=c["cost"], weeks=c["weeks"]) | {
                "prior_reason": f"Updated by experiment {b['experiment_id']} ({b['outcome']}, p = {b['p_value']:.3g}).", "tested_in": b["experiment_id"]}
        out.append(c)
    return out


def step_rank(ctx: StepContext) -> dict[str, Any]:
    from modules.causal_biology.workflows import _load_version, _pseudobulk
    from modules.experimental_science.candidates import qpcr_candidates, replication_candidate
    from modules.experimental_science.value import load_costs
    from modules.genomics.omni_genome_x.service import stability_genes

    adata, ref, data_path = _load_version(ctx, ctx.inputs["dataset_version_id"])
    bulk, names = _pseudobulk(ctx, adata)
    young, old = ctx.param("young_label"), ctx.param("old_label")
    if young not in bulk["labels"] or old not in bulk["labels"]:
        raise ReadinessError(f"Labels '{young}' and '{old}' must both be present.", details={"labels": sorted(set(bulk["labels"]))})
    with session_scope(ctx.factory) as session:
        stable = stability_genes(session)
    if stable is None:
        raise ReadinessError("No AGE-X gene-stability run yet; run aging.gene_stability_audit first.")
    genes = [g["symbol"] for g in sorted(stable["genes"], key=lambda g: g["mean_selection_rank"])][: int(ctx.param("top_genes"))]
    priors, accuracy = _priors(ctx)
    costs = load_costs()
    candidates = qpcr_candidates(bulk["profiles"], bulk["labels"], list(names), genes, costs, prior=priors["genes"][0], prior_reason=priors["genes"][1], young=young, old=old)
    majority = Counter(bulk["labels"]).most_common(1)[0][1] / len(bulk["labels"])
    if accuracy is not None:
        candidates.append(replication_candidate(accuracy, majority, costs, prior=priors["replication"][0], prior_reason=priors["replication"][1]))
    candidates = _apply_learning(ctx, candidates)
    ranked = sorted(candidates, key=lambda c: (-round(c["bits_per_100_cost"], 9), -(c["effect_lower_bound_d"] or 0)))  # ties: the stronger evidence first
    for i, c in enumerate(ranked, start=1):
        c["rank"] = i
    report = {"status": "completed_experiment_value_ranking", "dataset_ref": ref, "cell_type": ctx.param("cell_type"), "young": young, "old": old,
              "costs": costs, "candidates": ranked, "limitations": LIMITATIONS}
    paths = [write_json(ctx.workdir / "experiment-value.json", report), write_csv(ctx.workdir / "experiment-value.csv", [{k: v for k, v in c.items() if not isinstance(v, (dict, list))} for c in ranked])]
    passport = build_passport(inputs=[data_path], outputs=paths, configuration={k: ctx.param(k) for k in DEFAULTS}, limitations=LIMITATIONS,
                              establishes=["Which proposed experiments are expected to move belief in their claim most per unit cost, under the stated priors, effect sizes and costs."],
                              does_not_establish=["That any experiment will succeed.", "The true effect sizes."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    top = ranked[0] if ranked else None
    record_result(ctx, result_type=RESULT_TYPE, path=paths[0], summary={"candidates": len(ranked), "top": top["title"] if top else None, "top_bits_per_100_cost": top["bits_per_100_cost"] if top else None},
                  lineage={"dataset": ref, "stability_run_id": stable["run_id"]})
    return {"candidates": len(ranked)}


def register() -> None:
    register_workflow(WorkflowDef(
        id="experiments.value_ranking", version="1.0", title="Experiment Value Calculator: which experiment teaches the most per unit cost", module="experiments",
        required_inputs={"dataset_version_id": "Registered dataset AGE-X was built on (for effect sizes)."}, default_parameters=DEFAULTS,
        steps=(StepDef("rank", step_rank, description="Effect sizes, power, required sample size, expected information gain, ranking"),),
        description="Candidate experiments from AGE-X's genes and the falsification verdicts, powered from donor-level effects in the registered data.",
    ))
