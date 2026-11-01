"""Candidate experiments derived from the platform's own findings, with power from registered data."""
from __future__ import annotations

from typing import Any

import numpy as np

from modules.experimental_science.value import evaluate, power_binomial, power_two_sample, required_n, standardised_effect

ALPHA = 0.05


def qpcr_candidates(profiles: np.ndarray, labels: list[str], names: list[str], genes: list[str], costs: dict[str, Any], *, prior: float, prior_reason: str,
                    young: str, old: str) -> list[dict[str, Any]]:
    """One candidate per gene: measure it by qPCR in young against old animals, powered from the donor-level effect in the data."""
    from modules.aging.age_x.model import log1p_cpm

    design = costs["designs"]["qpcr_age_comparison"]
    items = costs["items"]
    Xn = np.asarray(log1p_cpm(profiles))
    y = np.asarray(labels)
    index = {n.upper(): i for i, n in enumerate(names)}
    out = []
    for gene in genes:
        j = index.get(gene.upper())
        if j is None:
            continue
        d = standardised_effect(Xn[y == young, j], Xn[y == old, j])
        n = required_n(d, 0.8, ALPHA, cap=int(design["max_animals_per_group"]))
        planned = n or int(design["max_animals_per_group"])
        power = power_two_sample(d, planned, ALPHA)
        cost = planned * (items["young_mouse"] + items["aged_mouse"]) + 2 * planned * (items["tissue_harvest"] + design["technical_replicates"] * items["qpcr_sample"])
        value = evaluate(prior=prior, power=power, alpha=ALPHA, cost=cost, weeks=design["weeks"])
        out.append({
            "id": f"qpcr-{gene}", "kind": "qpcr_age_comparison", "gene": gene,
            "title": f"Measure {gene} in liver of young and old mice by qPCR",
            "claim": f"{gene} expression in hepatocytes differs between young and old mice.",
            "design": f"{planned} young ({young}) and {planned} old ({old}) mice, liver, {design['technical_replicates']} technical replicates, two-sided t-test at α = {ALPHA}",
            "effect_size_d": d, "effect_source": f"donor-level log CPM in the registered data ({int((y == young).sum())} young, {int((y == old).sum())} old donors)",
            "animals_per_group": planned, "reaches_80_percent_power": n is not None, "prior_reason": prior_reason, **value,
        })
    return out


def replication_candidate(observed_accuracy: float, baseline: float, costs: dict[str, Any], *, prior: float, prior_reason: str) -> dict[str, Any]:
    """Sequence a new, independent cohort and test whether the classifier beats the majority baseline on it."""
    design = costs["designs"]["independent_cohort_scrnaseq"]
    items = costs["items"]
    n = int(design["donors_per_group"]) * int(design["groups"])
    power = power_binomial(observed_accuracy, baseline, n, ALPHA)
    per_group = int(design["donors_per_group"])
    cost = per_group * (items["young_mouse"] + 2 * items["aged_mouse"]) + n * (items["tissue_harvest"] + items["scrnaseq_sample"])
    return {
        "id": "replication-cohort", "kind": "independent_cohort_scrnaseq", "gene": None,
        "title": "Sequence an independent cohort and test the AGE-X classifier on it",
        "claim": "The AGE-X classifier predicts age stage in donors it has never seen.",
        "design": f"{n} new donors ({per_group} per age group), single-cell RNA-seq of liver, exact binomial test of accuracy against the {baseline:.0%} majority baseline at α = {ALPHA}",
        "effect_size_d": None, "effect_source": f"the {observed_accuracy:.0%} leave-one-donor-out accuracy on the registered data, assumed to carry over",
        "animals_per_group": per_group, "reaches_80_percent_power": power >= 0.8, "prior_reason": prior_reason,
        **evaluate(prior=prior, power=power, alpha=ALPHA, cost=cost, weeks=design["weeks"]),
    }
