"""Over-representation analysis: hypergeometric test with Benjamini-Hochberg FDR.

The universe must be the genes that could have been selected (the genes measured), restricted
to those annotated in the collection; otherwise p-values are too small.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np


def benjamini_hochberg(pvalues: Iterable[float]) -> list[float]:
    p = np.asarray(list(pvalues), dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0, 1)
    return out.tolist()


def enrich(hits: Iterable[str], universe: Iterable[str], sets: dict[str, tuple[str, set[str]]], *, collection: str,
           min_size: int = 5, max_size: int = 500, min_overlap: int = 1, restrict_universe: bool = True) -> dict[str, Any]:
    """Test every set against the hit list; returns tested sets sorted by p-value with q-values.

    ``restrict_universe`` limits the background to genes annotated somewhere in the collection (right
    for GO or Reactome, where unannotated genes could never be counted). For a single curated list
    such as GenAge, pass ``False``: every measured gene could have been on the list.
    """
    from scipy.stats import hypergeom

    universe_set = {g.upper() for g in universe}
    if restrict_universe:
        annotated = set().union(*(members for _, members in sets.values())) & universe_set if sets else set()
    else:
        annotated = universe_set
    hit_set = {g.upper() for g in hits} & annotated
    N, n = len(annotated), len(hit_set)
    rows = []
    for set_id, (name, members) in sets.items():
        members_u = members & annotated
        K = len(members_u)
        if K < min_size or K > max_size:
            continue
        overlap = sorted(hit_set & members_u)
        k = len(overlap)
        expected = n * K / N if N else 0.0
        rows.append({
            "collection": collection, "id": set_id, "name": name, "set_size": K, "overlap": k, "genes": overlap,
            "expected": expected, "fold_enrichment": (k / expected) if expected else None,
            "p_value": float(hypergeom.sf(k - 1, N, K, n)) if k else 1.0,
        })
    # FDR over every set that met the size criteria, including those with no hits.
    for row, q in zip(rows, benjamini_hochberg(r["p_value"] for r in rows), strict=True):
        row["q_value"] = q
    tested = len(rows)
    rows = sorted((r for r in rows if r["overlap"] >= max(1, min_overlap)), key=lambda r: (r["p_value"], -r["overlap"]))
    return {
        "collection": collection,
        "universe_annotated": N,
        "hits_annotated": n,
        "hits_not_annotated": sorted({g.upper() for g in hits} - annotated),
        "sets_tested": tested,
        "results": rows,
    }
