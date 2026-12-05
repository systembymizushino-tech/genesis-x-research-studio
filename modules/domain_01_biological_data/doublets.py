"""Doublet scores by nearest-neighbour comparison with simulated doublets (the Scrublet approach).

For each donor separately (cells from different animals cannot form a doublet):

1. simulate ``sim_ratio`` x n doublets by adding the raw counts of random pairs of observed cells;
2. normalise and log-transform observed and simulated cells alike, choose variable genes on the observed
   cells, z-score them with the observed means and spreads, and fit a PCA on the observed cells only;
3. build a k-nearest-neighbour graph over observed plus simulated cells, with ``k`` adjusted for the
   simulated share, and convert each cell's fraction of simulated neighbours ``q`` into a doublet score
   with the expected doublet rate ``rho`` and simulation ratio ``r`` (Wolock et al. 2019):
   ``score = q rho / r / ((1 - rho) - q (1 - rho - rho / r))``;
4. place the call threshold at Otsu's threshold of the simulated doublets' scores, but only when the
   simulated scores split into two separated modes (a two-component Gaussian mixture beats one on BIC and
   its components are apart by Ashman's D >= ``min_separation``); otherwise no
   threshold is set and no cell is called, because nothing distinguishes doublets from singlets.

What it can and cannot see: only heterotypic doublets (two transcriptionally different cells) stand out;
two cells of the same type look like one deeper cell. The detectable fraction (simulated doublets above
the threshold) is reported with every call, and donors with too few cells are not scored.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from modules.domain_01_biological_data.embedding import as_csr, log_normalise, variable_genes


def otsu(values: np.ndarray, bins: int = 100) -> float:
    v = np.asarray(values, dtype=float)
    if v.size == 0 or np.allclose(v.min(), v.max()):
        return float(v.max()) if v.size else 1.0
    counts, edges = np.histogram(v, bins=bins)
    centres = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(counts)
    w1 = w0[-1] - w0
    s0 = np.cumsum(counts * centres)
    m0 = np.divide(s0, w0, out=np.zeros_like(s0, dtype=float), where=w0 > 0)
    m1 = np.divide(s0[-1] - s0, w1, out=np.zeros_like(s0, dtype=float), where=w1 > 0)
    between = (w0 * w1 * (m0 - m1) ** 2)[:-1]
    best = np.flatnonzero(between >= between.max() * (1 - 1e-9))  # a gap between modes is a plateau: take its middle
    return float((edges[best[0] + 1] + edges[best[-1] + 1]) / 2)


def separation(values: np.ndarray, seed: int = 0) -> float:
    """Ashman's D between the two components of a Gaussian mixture fitted to ``values``; 0 when one component fits better (BIC).

    A split of a single skewed mode is not a separation, so the two-component fit has to win on BIC first.
    """
    from sklearn.mixture import GaussianMixture

    v = np.asarray(values, dtype=float).reshape(-1, 1)
    if len(v) < 20 or np.allclose(v.min(), v.max()):
        return 0.0
    one = GaussianMixture(1, random_state=seed).fit(v)
    two = GaussianMixture(2, random_state=seed, n_init=3).fit(v)
    if two.bic(v) >= one.bic(v):
        return 0.0
    m = two.means_.ravel()
    s2 = two.covariances_.ravel()
    return float(np.sqrt(2) * abs(m[0] - m[1]) / np.sqrt(s2[0] + s2[1]))


def score_donor(X: Any, *, expected_rate: float = 0.02, sim_ratio: float = 2.0, n_top: int = 1000, n_components: int = 20, seed: int = 0,
                min_separation: float = 2.0) -> dict[str, Any]:
    from sklearn.decomposition import PCA
    from sklearn.neighbors import NearestNeighbors

    rng = np.random.default_rng(seed)
    M = as_csr(X)
    n = M.shape[0]
    n_sim = int(round(sim_ratio * n))
    pairs = rng.integers(0, n, size=(n_sim, 2))
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    S = (M[pairs[:, 0]] + M[pairs[:, 1]]).tocsr()
    r = S.shape[0] / n
    Lo, Ls = log_normalise(M), log_normalise(S)
    genes = variable_genes(Lo, n_top=n_top)
    A, B = Lo[:, genes].toarray(), Ls[:, genes].toarray()
    mu, sd = A.mean(axis=0), A.std(axis=0)
    sd[sd == 0] = 1
    A, B = (A - mu) / sd, (B - mu) / sd
    k_pc = int(max(2, min(n_components, n - 1, len(genes))))
    model = PCA(n_components=k_pc, svd_solver="randomized", random_state=seed).fit(A)
    Z = np.vstack([model.transform(A), model.transform(B)])
    k = int(max(3, round(0.5 * np.sqrt(n))))
    k_adj = int(round(k * (1 + r)))
    nn = NearestNeighbors(n_neighbors=min(k_adj + 1, Z.shape[0])).fit(Z)
    _, idx = nn.kneighbors(Z)
    idx = idx[:, 1:]
    q = (idx >= n).mean(axis=1)
    rho = expected_rate
    denom = (1 - rho) - q * (1 - rho - rho / r)
    score = np.divide(q * rho / r, denom, out=np.ones_like(q), where=denom > 0)
    obs, sim = score[:n], score[n:]
    threshold = otsu(sim)
    sep = separation(sim, seed)
    if sep < min_separation:
        return {"scores": obs, "simulated_scores": sim, "threshold": None, "called": np.zeros(n, dtype=bool), "detectable_fraction": 0.0, "separation": sep,
                "k": k, "k_adjusted": k_adj, "n_simulated": int(S.shape[0]), "n_pcs": k_pc, "n_genes": int(len(genes))}
    called = obs > threshold
    detectable = float((sim > threshold).mean())
    return {"scores": obs, "simulated_scores": sim, "threshold": threshold, "called": called, "detectable_fraction": detectable, "separation": sep,
            "k": k, "k_adjusted": k_adj, "n_simulated": int(S.shape[0]), "n_pcs": k_pc, "n_genes": int(len(genes))}


def doublet_scores(X: Any, donors: Sequence[str], *, expected_rate: float = 0.02, sim_ratio: float = 2.0, min_cells: int = 100, seed: int = 0,
                   min_separation: float = 2.0) -> dict[str, Any]:
    M = as_csr(X)
    d = np.asarray([str(x) for x in donors])
    scores = np.full(M.shape[0], np.nan)
    called = np.zeros(M.shape[0], dtype=bool)
    per_donor, sim_all = [], []
    for i, donor in enumerate(sorted(set(d))):
        idx = np.flatnonzero(d == donor)
        if len(idx) < min_cells:
            per_donor.append({"donor_id": donor, "n_cells": int(len(idx)), "scored": False, "reason": f"{len(idx)} cells, fewer than {min_cells}"})
            continue
        res = score_donor(M[idx], expected_rate=expected_rate, sim_ratio=sim_ratio, seed=seed + i, min_separation=min_separation)
        scores[idx] = res["scores"]
        called[idx] = res["called"]
        sim_all.append(res["simulated_scores"])
        n_called = int(res["called"].sum())
        est = n_called / len(idx) / res["detectable_fraction"] if res["detectable_fraction"] > 0 else None
        per_donor.append({"donor_id": donor, "n_cells": int(len(idx)), "scored": True, "threshold": res["threshold"], "called": n_called, "separation": res["separation"],
                          **({"reason": f"simulated doublets do not form a separate mode (Ashman's D {res['separation']:.1f} < {min_separation}); no threshold set"} if res["threshold"] is None else {}),
                          "called_fraction": n_called / len(idx), "detectable_fraction": res["detectable_fraction"], "estimated_rate": est,
                          "median_score": float(np.median(res["scores"])), "k": res["k"], "n_simulated": res["n_simulated"]})
    scored = [p for p in per_donor if p["scored"]]
    finite = scores[np.isfinite(scores)]
    sim = np.concatenate(sim_all) if sim_all else np.array([])
    bins = np.linspace(0, max(float(finite.max()) if finite.size else 1.0, float(sim.max()) if sim.size else 1.0, 1e-6), 41)
    return {
        "expected_rate": expected_rate, "sim_ratio": sim_ratio, "min_cells_per_donor": min_cells, "min_separation": min_separation,
        "donors_thresholded": sum(1 for p in scored if p.get("threshold") is not None),
        "n_scored": int(np.isfinite(scores).sum()), "n_called": int(called.sum()),
        "called_fraction": float(called.sum() / max(np.isfinite(scores).sum(), 1)),
        "per_donor": per_donor, "donors_scored": len(scored),
        "histogram": {"edges": [float(b) for b in bins], "observed": [int(c) for c in np.histogram(finite, bins=bins)[0]],
                      "simulated": [int(c) for c in np.histogram(sim, bins=bins)[0]]},
        "_per_cell": {"score": scores, "called": called},
    }
