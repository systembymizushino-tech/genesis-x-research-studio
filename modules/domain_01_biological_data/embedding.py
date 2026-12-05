"""Shared single-cell preprocessing for the audits: library-size normalisation, variable genes and PCA.

Kept deliberately plain (no clustering, no imputation) so every number in an audit can be traced to the
raw counts: counts are scaled to ``target_sum`` per cell, ``log1p``-transformed, the most variable genes
are taken by variance of the log values among genes detected in enough cells, and a randomised PCA is
fitted with a fixed seed.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy import sparse


def as_csr(X: Any) -> sparse.csr_matrix:
    if sparse.issparse(X):
        return X.tocsr().astype(np.float32)
    return sparse.csr_matrix(np.asarray(X, dtype=np.float32))


def log_normalise(X: Any, target_sum: float = 1e4) -> sparse.csr_matrix:
    """``log1p(counts / total * target_sum)`` per cell; cells with no counts stay zero."""
    M = as_csr(X)
    totals = np.asarray(M.sum(axis=1)).ravel()
    scale = np.divide(target_sum, totals, out=np.zeros_like(totals, dtype=np.float64), where=totals > 0)
    out = sparse.diags(scale.astype(np.float32)) @ M
    out.data = np.log1p(out.data)
    return out.tocsr()


def variable_genes(L: sparse.csr_matrix, n_top: int = 2000, min_cells: int = 3) -> np.ndarray:
    """Indices of the ``n_top`` genes with the largest variance of log-normalised expression."""
    detected = np.asarray((L > 0).sum(axis=0)).ravel()
    mean = np.asarray(L.mean(axis=0)).ravel()
    sq = np.asarray(L.multiply(L).mean(axis=0)).ravel()
    var = np.maximum(sq - mean**2, 0)
    var[detected < min_cells] = -1
    order = np.argsort(-var, kind="stable")
    keep = order[: min(n_top, int((var >= 0).sum()))]
    return np.sort(keep)


def pca(L: sparse.csr_matrix, genes: Sequence[int], n_components: int = 30, seed: int = 0) -> dict[str, Any]:
    """PCA of the selected genes (centred, not scaled), with the share of variance each component carries."""
    from sklearn.decomposition import PCA

    dense = L[:, np.asarray(genes)].toarray()
    k = int(max(1, min(n_components, dense.shape[0] - 1, dense.shape[1])))
    model = PCA(n_components=k, svd_solver="randomized", random_state=seed)
    scores = model.fit_transform(dense)
    total = float(dense.var(axis=0, ddof=1).sum()) if dense.shape[0] > 1 else 0.0
    return {"scores": scores.astype(np.float32), "explained_variance_ratio": model.explained_variance_ratio_.astype(float),
            "total_variance": total, "model": model, "genes": np.asarray(genes)}


def embed(X: Any, *, n_top: int = 2000, n_components: int = 30, seed: int = 0) -> dict[str, Any]:
    L = log_normalise(X)
    genes = variable_genes(L, n_top=n_top)
    return pca(L, genes, n_components=n_components, seed=seed) | {"log": L}
