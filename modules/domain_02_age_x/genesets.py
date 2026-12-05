"""Gene-set scores with age at the donor level, calibrated against matched random gene sets.

For one context (a tissue and cell type in the harmonised pseudobulk), every donor has one profile.
A gene set's score for a donor is the mean, over the set's genes, of each gene's log-CPM z-scored
across the context's donors. The score's association with age is Spearman's rho between score and
stage (in months; an open "20+" stage counts as its lower bound), with a permutation p-value over
donors. Because co-expressed genes make any large set look coherent, rho is also compared with
``n_random`` gene sets of the same size drawn to match the set's expression level (deciles of mean
log-CPM): the report gives the observed rho's percentile among them.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats


def load_go(path: str | Path) -> tuple[dict[str, str], dict[str, set[str]], dict[str, str]]:
    """GO names to ids, children by id (is_a and part_of) and ids to names, from an OBO file; obsolete terms skipped."""
    names, children, id_name = {}, {}, {}
    term: dict[str, Any] = {}

    def flush() -> None:
        if term.get("id", "").startswith("GO:") and not term.get("obsolete"):
            names[term["name"]] = term["id"]
            id_name[term["id"]] = term["name"]
            for parent in term.get("parents", []):
                children.setdefault(parent, set()).add(term["id"])

    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line in ("[Term]", "[Typedef]"):
                flush()
                term = {} if line == "[Term]" else {"id": "typedef"}
            elif line.startswith("id: "):
                term["id"] = line[4:]
            elif line.startswith("name: "):
                term["name"] = line[6:]
            elif line.startswith("is_a: "):
                term.setdefault("parents", []).append(line[6:16])
            elif line.startswith("relationship: part_of "):
                term.setdefault("parents", []).append(line[22:32])
            elif line.startswith("is_obsolete: true"):
                term["obsolete"] = True
    flush()
    return names, children, id_name


def descendants(roots: Iterable[str], children: dict[str, set[str]]) -> set[str]:
    out, stack = set(), list(roots)
    while stack:
        node = stack.pop()
        if node in out:
            continue
        out.add(node)
        stack.extend(children.get(node, ()))
    return out


def resolve_terms(go_names: Sequence[str], names: dict[str, str]) -> tuple[list[str], list[str]]:
    found = [names[n] for n in go_names if n in names]
    missing = [n for n in go_names if n not in names]
    return found, missing


def parse_human_symbols(text: str) -> list[str]:
    return [s for s in re.split(r"[,;/ ]+", text or "") if re.fullmatch(r"[A-Z0-9][A-Z0-9\-\.]*", s or "")]


def context_matrix(counts: np.ndarray, symbols: Sequence[str], *, min_cpm: float = 1.0, min_fraction: float = 0.5) -> tuple[np.ndarray, list[str], np.ndarray]:
    """Z-scored log-CPM (donors x expressed genes), the genes' upper-case symbols and their mean log-CPM."""
    counts = np.asarray(counts, dtype=float)
    libs = np.maximum(counts.sum(axis=1, keepdims=True), 1)
    cpm = counts / libs * 1e6
    keep = (cpm >= min_cpm).mean(axis=0) >= min_fraction
    L = np.log2(cpm[:, keep] + 1)
    sd = L.std(axis=0, ddof=1)
    ok = sd > 0
    L, mean = L[:, ok], L[:, ok].mean(axis=0)
    Z = (L - mean) / L.std(axis=0, ddof=1)
    genes = [str(s).upper() for s, k in zip(np.asarray(symbols)[keep], ok, strict=True) if k]
    return Z, genes, mean


def _rank_rows(M: np.ndarray) -> np.ndarray:
    return np.apply_along_axis(stats.rankdata, -1, np.atleast_2d(M))


def _corr_rows(a: np.ndarray, B: np.ndarray) -> np.ndarray:
    a = a - a.mean()
    B = B - B.mean(axis=1, keepdims=True)
    den = np.sqrt((a**2).sum() * (B**2).sum(axis=1))
    return np.divide(B @ a, den, out=np.zeros(B.shape[0]), where=den > 0)


def perm_spearman(x: np.ndarray, y: np.ndarray, *, n_perm: int, rng: np.random.Generator) -> tuple[float, float]:
    """Spearman's rho and a two-sided permutation p-value (permuting ``y`` over donors)."""
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    rho = float(_corr_rows(ry, rx[None, :])[0])
    perms = np.stack([rng.permutation(len(ry)) for _ in range(n_perm)])
    null = _corr_rows(rx, ry[perms])
    return rho, float((1 + np.sum(np.abs(null) >= abs(rho) - 1e-12)) / (n_perm + 1))


def score_sets(Z: np.ndarray, genes: Sequence[str], mean: np.ndarray, months: np.ndarray, sets: dict[str, set[str]], *, min_genes: int = 5,
               n_random: int = 200, n_perm: int = 999, seed: int = 0) -> dict[str, dict[str, Any]]:
    rng = np.random.default_rng(seed)
    pos = {g: i for i, g in enumerate(genes)}
    deciles = np.searchsorted(np.quantile(mean, np.linspace(0, 1, 11)[1:-1]), mean)
    pools = {d: np.flatnonzero(deciles == d) for d in range(10)}
    r_months = stats.rankdata(months)
    out = {}
    for name, members in sets.items():
        idx = np.asarray(sorted(pos[g] for g in members if g in pos), dtype=int)
        if len(idx) < min_genes:
            out[name] = {"n_genes": int(len(idx)), "scored": False, "reason": f"{len(idx)} of the set's genes are expressed here; need {min_genes}"}
            continue
        score = Z[:, idx].mean(axis=1)
        rho, p = perm_spearman(score, months, n_perm=n_perm, rng=rng)
        need = {int(d): int((deciles[idx] == d).sum()) for d in np.unique(deciles[idx])}
        rand_scores = np.stack([Z[:, np.concatenate([rng.choice(pools[d], size=k, replace=len(pools[d]) < k) for d, k in need.items()])].mean(axis=1) for _ in range(n_random)])
        rand = _corr_rows(r_months, _rank_rows(rand_scores))
        pct = float((rand < rho).mean() + 0.5 * (rand == rho).mean())
        out[name] = {"n_genes": int(len(idx)), "scored": True, "rho": rho, "p": p, "random_percentile": pct,
                     "random_rho_median": float(np.median(rand)), "beyond_random": bool(pct < 0.025 or pct > 0.975),
                     "donor_scores": [round(float(v), 4) for v in score]}
    return out


def months_of(stages: Sequence[str]) -> np.ndarray:
    out = []
    for s in stages:
        m = re.search(r"(\d+(?:\.\d+)?)", str(s))
        out.append(float(m.group(1)) if m else np.nan)
    return np.asarray(out)
