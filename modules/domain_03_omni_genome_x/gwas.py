"""Human genetic evidence for age-associated genes: the GWAS Catalog (LongevityMap is read by Domain 02's atlas).

``gwas_genes`` reads the GWAS Catalog associations file and, for each trait group in the configuration
(a list of case-insensitive phrases found in the catalog's mapped trait, or, with a leading ``=``, equal
to the whole trait), collects the genes the
catalog maps genome-wide significant associations to (``MAPPED_GENE``; intergenic entries name both
flanking genes). The traits that matched are reported with their counts, so a group's definition can be
checked. Human genes reach mouse through MGI homology classes.

``overlap`` tests whether a context's significant genes include more trait genes than expected from
the genes tested in that context (hypergeometric), with Benjamini-Hochberg FDR across all tests. A gene
near a GWAS hit is a candidate, not the causal gene: the catalog's mapping is positional.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

_SPLIT = re.compile(r"\s*[,;]\s*|\s+-\s+|\s+x\s+")


def _rows(path: Path):
    if str(path).endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.endswith(".tsv"))
            with z.open(name) as handle:
                yield from csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8", errors="replace"), delimiter="\t")
    else:
        with open(path, encoding="utf-8", errors="replace") as handle:
            yield from csv.DictReader(handle, delimiter="\t")


def _pvalue(row: dict[str, str]) -> float | None:
    for key in ("P-VALUE", "P_VALUE"):
        try:
            return float(row.get(key) or "nan")
        except ValueError:
            continue
    return None


def gwas_genes(path: Path, groups: dict[str, list[str]], *, p_max: float) -> dict[str, Any]:
    phrases = {g: [p.lower() for p in ps] for g, ps in groups.items()}
    genes: dict[str, set[str]] = defaultdict(set)
    traits: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    studies: dict[str, set[str]] = defaultdict(set)
    n_rows = 0
    for r in _rows(path):
        n_rows += 1
        trait = (r.get("MAPPED_TRAIT") or r.get("DISEASE/TRAIT") or "").lower()
        hit = [g for g, ps in phrases.items() if any((trait == p[1:]) if p.startswith("=") else (p in trait) for p in ps)]
        if not hit:
            continue
        p = _pvalue(r)
        if p is None or not p <= p_max:
            continue
        mapped = [x for x in _SPLIT.split(r.get("MAPPED_GENE") or "") if x and x.upper() not in ("NR", "INTERGENIC")]
        for g in hit:
            genes[g].update(x.upper() for x in mapped)
            traits[g][r.get("MAPPED_TRAIT") or r.get("DISEASE/TRAIT") or ""] += 1
            studies[g].add(r.get("STUDY ACCESSION") or r.get("PUBMEDID") or "")
    return {"rows_read": n_rows, "p_max": p_max,
            "groups": {g: {"genes": sorted(genes[g]), "n_genes": len(genes[g]), "n_studies": len(studies[g] - {""}),
                           "traits": dict(sorted(traits[g].items(), key=lambda kv: -kv[1])[:25])} for g in groups}}


def bh(p: Iterable[float]) -> np.ndarray:
    p = np.asarray(list(p), dtype=float)
    if not len(p):
        return p
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(q)
    out[order] = np.minimum(q, 1)
    return out


def overlap(hits: set[str], background: set[str], trait_genes: set[str]) -> dict[str, Any]:
    t = trait_genes & background
    h = hits & background
    k = len(h & t)
    N, K, n = len(background), len(t), len(h)
    p = float(stats.hypergeom.sf(k - 1, N, K, n)) if K and n else 1.0
    return {"overlap": k, "hits": n, "trait_genes_in_background": K, "background": N, "expected": n * K / N if N else 0.0,
            "fold": (k / (n * K / N)) if N and K and n else None, "p": p, "genes": sorted(h & t)}
