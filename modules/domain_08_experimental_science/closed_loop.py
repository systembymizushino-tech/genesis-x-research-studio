"""Closed-loop learning (foundational service 10): observations back into beliefs and plans.

An experiment created from a ranked candidate carries its claim, its pre-registered test (two
groups, alpha) and its planned power. Observations are recorded against it; concluding it runs
the pre-registered test on the data, updates the probability of the claim by Bayes' rule, and
attaches the outcome to the claim as experimental evidence. Promoting the claim stays a human
reviewer's decision in the evidence engine.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import ConflictError, NotFoundError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Experiment, Observation
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require
from modules.domain_08_experimental_science.value import information


def experiment_from_candidate(session: Session, principal: Principal, candidate: dict[str, Any], *, ranking_result_id: str) -> Experiment:
    require(principal, "experiment.create")
    design = {
        "candidate_id": candidate["id"], "kind": candidate["kind"], "claim": candidate["claim"], "gene": candidate.get("gene"), "design": candidate["design"],
        "direction": candidate.get("direction"),
        "alpha": candidate["alpha"], "planned_power": candidate["power"], "prior": candidate["prior"], "prior_reason": candidate["prior_reason"],
        "animals_per_group": candidate["animals_per_group"], "expected_bits": candidate["expected_bits"], "ranking_result_id": ranking_result_id,
        "test": "two-sided Welch t-test between conditions.group values" if candidate["kind"] == "qpcr_age_comparison" else "exact binomial test of accuracy against the majority baseline",
    }
    experiment = Experiment(id=new_id("experiment"), title=candidate["title"], protocol_version="1", design=design,
                            controls={"groups": ["young", "old"]} if candidate["kind"] == "qpcr_age_comparison" else {}, status="planned", kind="experiment")
    session.add(experiment)
    session.flush()
    record_event(session, principal, "experiment.create", "experiment", experiment.id, details={"from_candidate": candidate["id"]})
    return experiment


def record_observations(session: Session, principal: Principal, experiment_id: str, rows: list[dict[str, Any]]) -> list[Observation]:
    require(principal, "experiment.create")
    experiment = session.get(Experiment, experiment_id)
    if experiment is None:
        raise NotFoundError(f"Experiment {experiment_id} not found.")
    if experiment.status == "concluded":
        raise ConflictError("This experiment is concluded; record observations on a new one.")
    out = []
    for row in rows:
        value = row.get("value")
        ok = value is not None and math.isfinite(float(value))
        obs = Observation(id=new_id("observation"), experiment_id=experiment_id, measurement=row["measurement"], value=float(value) if ok else None, unit=row.get("unit"),
                          quality_status="passed" if ok else "failed_non_finite", conditions=row.get("conditions") or {}, replicate=row.get("replicate"),
                          recorded_by=principal.name, notes=row.get("notes"))
        session.add(obs)
        out.append(obs)
    experiment.status = "running"
    session.flush()
    record_event(session, principal, "experiment.observations", "experiment", experiment_id, details={"count": len(out)})
    return out


def analyse(experiment: Experiment, observations: list[Observation]) -> dict[str, Any]:
    """Run the pre-registered two-group test on passed observations (biological replicates averaged first)."""
    from scipy import stats

    groups: dict[str, dict[str, list[float]]] = {}
    for o in observations:
        if o.quality_status != "passed" or o.value is None:
            continue
        group = str((o.conditions or {}).get("group", ""))
        animal = str((o.conditions or {}).get("animal", o.id))
        groups.setdefault(group, {}).setdefault(animal, []).append(o.value)
    names = sorted(g for g in groups if g)
    if len(names) != 2:
        raise ValidationFailedError("Observations need exactly two groups in conditions.group (for example young and old).", details={"groups": names})
    # Compare in the registered order (reference first, e.g. young then old), so a positive effect means higher in the second group.
    registered = [str(g) for g in (experiment.controls or {}).get("groups", [])]
    if sorted(registered) == names:
        names = registered
    ref, other = names
    a = np.asarray([np.mean(v) for v in groups[ref].values()])
    b = np.asarray([np.mean(v) for v in groups[other].values()])
    if len(a) < 2 or len(b) < 2:
        raise ValidationFailedError("Each group needs at least two animals.")
    t = stats.ttest_ind(b, a, equal_var=False)
    pooled = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2)) or float("nan")
    alpha = float(experiment.design.get("alpha", 0.05))
    d = float((b.mean() - a.mean()) / pooled)
    observed = f"higher in {other}" if d > 0 else f"lower in {other}"
    expected = experiment.design.get("direction")
    return {"groups": {ref: {"n": len(a), "mean": float(a.mean())}, other: {"n": len(b), "mean": float(b.mean())}}, "comparison": f"{other} against {ref}",
            "statistic": float(t.statistic), "p_value": float(t.pvalue), "effect_size_d": d, "alpha": alpha,
            "direction_observed": observed, "direction_expected": expected, "direction_matches": None if not expected else expected == observed,
            "outcome": "positive" if t.pvalue < alpha else "negative"}


def conclude(session: Session, principal: Principal, experiment_id: str, *, claim_id: str | None = None) -> dict[str, Any]:
    from genesis_x_evidence.service import attach_analysis

    require(principal, "experiment.create")
    experiment = session.get(Experiment, experiment_id)
    if experiment is None:
        raise NotFoundError(f"Experiment {experiment_id} not found.")
    if experiment.status == "concluded":
        return experiment.design.get("conclusion", {})
    observations = list(session.execute(select(Observation).where(Observation.experiment_id == experiment_id)).scalars())
    analysis = analyse(experiment, observations)
    design = experiment.design or {}
    info = information(float(design.get("prior", 0.5)), float(design.get("planned_power", 0.8)), analysis["alpha"])
    posterior = info["posterior_if_positive"] if analysis["outcome"] == "positive" else info["posterior_if_negative"]
    relation = "supports" if analysis["outcome"] == "positive" else "contradicts"
    claim, _created = attach_analysis(
        session, principal, claim_id=claim_id,
        claim={"statement": design.get("claim") or experiment.title, "claim_type": "hypothesis", "method": design.get("test"),
               "uncertainty": f"Planned power {design.get('planned_power', 0):.2f}; prior {design.get('prior', 0.5):.2f} ({design.get('prior_reason', '')})."},
        source={"source_type": "experimental_observation", "citation": f"GENESIS-X experiment {experiment.id}: {experiment.title}",
                "independence_group": f"experiment:{experiment.id}"},
        relation=relation, strength="moderate" if float(design.get("planned_power", 0)) >= 0.8 else "weak",
        limitations=f"p = {analysis['p_value']:.3g} against alpha {analysis['alpha']}; {sum(g['n'] for g in analysis['groups'].values())} animals.",
    )
    conclusion = {"analysis": analysis, "prior": info["prior"], "posterior": posterior, "relation": relation, "claim_id": claim.id,
                  "next_step": "Re-rank the remaining candidates (experiments.value_ranking): the updated belief changes what is worth doing next."}
    experiment.design = design | {"conclusion": conclusion}
    experiment.status = "concluded"
    session.flush()
    record_event(session, principal, "experiment.conclude", "experiment", experiment.id, details={"outcome": analysis["outcome"], "claim_id": claim.id})
    return conclusion
