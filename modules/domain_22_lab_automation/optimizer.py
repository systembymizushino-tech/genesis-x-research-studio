"""Bayesian optimisation for lab campaigns: a Latin hypercube start, then a Gaussian process with expected improvement.

The optimiser proposes conditions; people decide whether to run them and record what they measured.
Everything works in the unit cube internally and minimises; a campaign that maximises negates its
measurements. ``benchmark`` compares it with random search on standard analytic test functions, which
tests the software, not lab performance.
"""
from __future__ import annotations

import math
import warnings
from typing import Any, Callable

import numpy as np
from scipy.stats import norm, qmc

# --- Test functions (minimisation; known global minima) ----------------------------------------

def branin(x: np.ndarray) -> float:
    """Branin-Hoo on [-5, 10] x [0, 15]; global minimum 0.397887 at three points."""
    x1, x2 = float(x[0]), float(x[1])
    b, c, t = 5.1 / (4 * math.pi ** 2), 5 / math.pi, 1 / (8 * math.pi)
    return (x2 - b * x1 ** 2 + c * x1 - 6) ** 2 + 10 * (1 - t) * math.cos(x1) + 10


HARTMANN3_A = np.array([[3.0, 10, 30], [0.1, 10, 35], [3.0, 10, 30], [0.1, 10, 35]])
HARTMANN3_P = 1e-4 * np.array([[3689, 1170, 2673], [4699, 4387, 7470], [1091, 8732, 5547], [381, 5743, 8828]])
HARTMANN3_ALPHA = np.array([1.0, 1.2, 3.0, 3.2])


def hartmann3(x: np.ndarray) -> float:
    """Hartmann-3 on [0, 1]^3; global minimum -3.86278 at (0.114614, 0.555649, 0.852547)."""
    x = np.asarray(x, dtype=float)
    return float(-np.sum(HARTMANN3_ALPHA * np.exp(-np.sum(HARTMANN3_A * (x - HARTMANN3_P) ** 2, axis=1))))


FUNCTIONS: dict[str, dict[str, Any]] = {
    "branin": {"f": branin, "bounds": [(-5.0, 10.0), (0.0, 15.0)], "minimum": 0.397887357729738, "label": "Branin-Hoo (2-D)"},
    "hartmann3": {"f": hartmann3, "bounds": [(0.0, 1.0)] * 3, "minimum": -3.86278214782076, "label": "Hartmann-3 (3-D)"},
}


# --- Gaussian process ------------------------------------------------------------------------

def _scale(x: np.ndarray, bounds: list[tuple[float, float]]) -> np.ndarray:
    lo, hi = np.array([b[0] for b in bounds]), np.array([b[1] for b in bounds])
    return lo + np.asarray(x) * (hi - lo)


def _unscale(x: np.ndarray, bounds: list[tuple[float, float]]) -> np.ndarray:
    lo, hi = np.array([b[0] for b in bounds]), np.array([b[1] for b in bounds])
    return (np.asarray(x, dtype=float) - lo) / (hi - lo)


def latin_hypercube(n: int, d: int, seed: int) -> np.ndarray:
    return qmc.LatinHypercube(d=d, seed=np.random.default_rng(seed)).random(n)


def fit_gp(X: np.ndarray, y: np.ndarray, seed: int = 0):
    """GP on the unit cube: constant x Matern-5/2 with per-dimension length scales, plus noise; y standardised."""
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel

    d = X.shape[1]
    kernel = ConstantKernel(1.0, (1e-3, 1e3)) * Matern(length_scale=np.full(d, 0.3), length_scale_bounds=(1e-2, 1e1), nu=2.5) \
        + WhiteKernel(1e-4, (1e-8, 1e-1))
    gp = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=2, random_state=seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gp.fit(X, y)
    return gp


def expected_improvement(mu: np.ndarray, sigma: np.ndarray, best: float, xi: float = 0.01) -> np.ndarray:
    """EI for minimisation."""
    sigma = np.maximum(sigma, 1e-12)
    imp = best - mu - xi
    z = imp / sigma
    return imp * norm.cdf(z) + sigma * norm.pdf(z)


def propose(X: np.ndarray, y: np.ndarray, *, seed: int, candidates: int = 2000) -> dict[str, Any]:
    """Next point in the unit cube by maximising EI over random and local candidates."""
    rng = np.random.default_rng(seed)
    d = X.shape[1]
    gp = fit_gp(X, y, seed=seed)
    best_i = int(np.argmin(y))
    local = np.clip(X[best_i] + rng.normal(0, 0.05, size=(candidates // 4, d)), 0, 1)
    cand = np.vstack([rng.random((candidates, d)), local])
    mu, sd = gp.predict(cand, return_std=True)
    ei = expected_improvement(mu, sd, float(np.min(y)))
    k = int(np.argmax(ei))
    return {"x": cand[k], "expected_improvement": float(ei[k]), "predicted_mean": float(mu[k]), "predicted_sd": float(sd[k]), "gp": gp}


def optimise(f: Callable[[np.ndarray], float], bounds: list[tuple[float, float]], *, budget: int, initial: int, seed: int,
             method: str = "gp_ei", candidates: int = 2000) -> dict[str, Any]:
    """One optimisation run; returns every evaluation and the best value after each one."""
    d = len(bounds)
    rng = np.random.default_rng(seed)
    if method == "random":
        U = rng.random((budget, d))
    else:
        U = latin_hypercube(min(initial, budget), d, seed)
    ys = [f(_scale(u, bounds)) for u in U]
    U = np.asarray(U)
    while method == "gp_ei" and len(ys) < budget:
        nxt = propose(U, np.asarray(ys), seed=seed * 1000 + len(ys), candidates=candidates)["x"]
        U = np.vstack([U, nxt])
        ys.append(f(_scale(nxt, bounds)))
    y = np.asarray(ys)
    return {"method": method, "seed": seed, "x": _scale(U, bounds).tolist(), "y": y.tolist(), "best_so_far": np.minimum.accumulate(y).tolist()}


def benchmark(functions: list[str], *, budget: int, initial: int, repeats: int, seed: int, candidates: int = 2000) -> dict[str, Any]:
    """GP-EI against random search, paired by seed, on analytic functions with known minima."""
    from scipy.stats import wilcoxon

    out = []
    for name in functions:
        spec = FUNCTIONS[name]
        runs = {m: [optimise(spec["f"], spec["bounds"], budget=budget, initial=initial, seed=seed + r, method=m, candidates=candidates)
                    for r in range(repeats)] for m in ("gp_ei", "random")}
        regret = {m: np.asarray([np.asarray(run["best_so_far"]) - spec["minimum"] for run in runs[m]]) for m in runs}
        final = {m: regret[m][:, -1] for m in regret}
        wins = int(np.sum(final["gp_ei"] < final["random"]))
        ties = int(np.sum(np.isclose(final["gp_ei"], final["random"])))
        try:
            p = float(wilcoxon(final["gp_ei"], final["random"]).pvalue) if repeats >= 5 and not np.allclose(final["gp_ei"], final["random"]) else None
        except ValueError:
            p = None
        out.append({
            "function": name, "label": spec["label"], "dimensions": len(spec["bounds"]), "known_minimum": spec["minimum"],
            "methods": {m: {
                "final_regret_median": float(np.median(final[m])), "final_regret_q25": float(np.quantile(final[m], 0.25)),
                "final_regret_q75": float(np.quantile(final[m], 0.75)), "final_regret_min": float(np.min(final[m])), "final_regret_max": float(np.max(final[m])),
                "median_curve": np.median(regret[m], axis=0).tolist(), "q25_curve": np.quantile(regret[m], 0.25, axis=0).tolist(),
                "q75_curve": np.quantile(regret[m], 0.75, axis=0).tolist(), "final_regret_per_seed": final[m].tolist(),
            } for m in ("gp_ei", "random")},
            "paired": {"gp_ei_better": wins, "ties": ties, "random_better": repeats - wins - ties, "repeats": repeats, "wilcoxon_p": p},
        })
    return {"budget": budget, "initial_points": initial, "repeats": repeats, "seed": seed, "candidates": candidates, "results": out}
