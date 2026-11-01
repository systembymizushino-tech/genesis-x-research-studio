"""Experiment Value Calculator (Domain H additional module).

Ranks candidate experiments by how much each is expected to change what we believe about a
claim, per unit of cost. The arithmetic is explicit:

* Power of the planned design from an effect size estimated on registered data (two-sample
  t-test, non-central t), or of a replication as a binomial test against the majority baseline.
* A Bayesian update: with prior probability p that the claim is true, power 1 - beta and false
  positive rate alpha, the posterior after a positive or a negative result follows from Bayes'
  rule, and the expected information gain is the drop in entropy (bits) averaged over outcomes.
* Value = expected bits gained per 100 cost units. Costs are planning weights relative to one
  qPCR sample, kept in configs/experiments/costs.yaml so a lab can put in its own prices.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from genesis_x_core.paths import PROJECT_ROOT
from modules.domain_08_experimental_science.config import settings

COSTS_FILE = PROJECT_ROOT / settings()["costs_file"]  # configs/experiments/costs.yaml, named in this module's config.yaml


def load_costs(path: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((path or COSTS_FILE).read_text(encoding="utf-8"))


def power_two_sample(d: float, n_per_group: int, alpha: float = 0.05) -> float:
    """Power of a two-sided two-sample t-test with ``n_per_group`` per arm for standardised effect ``d``."""
    from scipy import stats

    if n_per_group < 2:
        return 0.0
    df = 2 * n_per_group - 2
    nc = abs(d) * math.sqrt(n_per_group / 2)
    crit = stats.t.ppf(1 - alpha / 2, df)
    return float(stats.nct.sf(crit, df, nc) + stats.nct.cdf(-crit, df, nc))


def required_n(d: float, power: float = 0.8, alpha: float = 0.05, cap: int = 500) -> int | None:
    """Smallest n per group reaching ``power``; None when even ``cap`` animals per group would not."""
    if d == 0:
        return None
    for n in range(2, cap + 1):
        if power_two_sample(d, n, alpha) >= power:
            return n
    return None


def power_binomial(p_true: float, p_null: float, n: int, alpha: float = 0.05) -> float:
    """Power of a one-sided exact binomial test that accuracy exceeds ``p_null`` when it is really ``p_true``."""
    from scipy import stats

    k = int(stats.binom.isf(alpha, n, p_null)) + 1  # smallest count rejecting at level alpha
    return float(stats.binom.sf(k - 1, n, p_true))


def _entropy(p: float) -> float:
    return 0.0 if p <= 0 or p >= 1 else -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def information(prior: float, power: float, alpha: float = 0.05) -> dict[str, float]:
    """Posterior after each outcome and the expected entropy reduction, in bits."""
    p_pos = prior * power + (1 - prior) * alpha
    post_pos = prior * power / p_pos if p_pos > 0 else prior
    p_neg = 1 - p_pos
    post_neg = prior * (1 - power) / p_neg if p_neg > 0 else prior
    gain = _entropy(prior) - (p_pos * _entropy(post_pos) + p_neg * _entropy(post_neg))
    return {"prior": prior, "probability_positive": p_pos, "posterior_if_positive": post_pos, "posterior_if_negative": post_neg, "expected_bits": max(0.0, gain)}


def evaluate(*, prior: float, power: float, alpha: float, cost: float, weeks: float) -> dict[str, float]:
    info = information(prior, power, alpha)
    return info | {"power": power, "alpha": alpha, "cost": cost, "weeks": weeks, "bits_per_100_cost": 100 * info["expected_bits"] / cost if cost > 0 else 0.0}


def effect_lower_bound(d: float, n1: int, n2: int, confidence: float = 0.90) -> float:
    """Lower end of the two-sided ``confidence`` interval for |d|, by inverting the non-central t distribution.

    Zero when the observed difference is not distinguishable from none at that confidence.
    """
    from scipy import optimize, stats

    if n1 < 2 or n2 < 2 or not math.isfinite(d):
        return 0.0
    scale = math.sqrt(n1 * n2 / (n1 + n2))
    t_obs, df, tail = abs(d) * scale, n1 + n2 - 2, (1 - confidence) / 2
    if stats.nct.sf(t_obs, df, 0.0) >= tail:
        return 0.0
    nc = optimize.brentq(lambda x: stats.nct.sf(t_obs, df, x) - tail, 0.0, t_obs)
    return float(nc / scale)


def planning_effect(d: float, n1: int, n2: int, planning: dict[str, Any]) -> float:
    """The effect a plan should assume: the confidence lower bound of |d|, capped (see costs.yaml, planning)."""
    lower = effect_lower_bound(d, n1, n2, float(planning.get("confidence", 0.90)))
    return min(lower, float(planning.get("max_effect_size_d", 2.0)))


def standardised_effect(young: np.ndarray, old: np.ndarray) -> float:
    """Cohen's d between two groups of donor-level values (pooled SD)."""
    young, old = np.asarray(young, float), np.asarray(old, float)
    n1, n2 = len(young), len(old)
    if n1 < 2 or n2 < 2:
        return 0.0
    pooled = math.sqrt(((n1 - 1) * young.var(ddof=1) + (n2 - 1) * old.var(ddof=1)) / (n1 + n2 - 2))
    return 0.0 if pooled == 0 else float((old.mean() - young.mean()) / pooled)
