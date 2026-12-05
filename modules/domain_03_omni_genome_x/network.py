"""Protein interaction networks around age-associated genes (STRING), with a degree-matched null.

STRING links name proteins by Ensembl protein id; GENCODE transcripts carry the protein id and gene
name, so ``protein_symbols`` maps one to the other (ids are compared without their version suffix).
Proteins that do not map are counted, never guessed.

For a set of genes (one context's significant genes), ``interaction_enrichment`` counts the STRING
edges among them at or above ``min_score`` and compares the count with random gene sets drawn from the
same background (the genes tested in that context and present in STRING) matched on degree, because
hub-rich sets have many edges by chance. The p-value is the share of random sets with at least as many
edges ((k + 1) / (n + 1)). Modules are the connected components of the induced subnetwork.
"""
from __future__ import annotations

import gzip
import re
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

_PID = re.compile(r'protein_id "(ENS[A-Z]*P\d+)')
_NAME = re.compile(r'gene_name "([^"]+)"')


def protein_symbols(gtf_path: str | Path) -> dict[str, str]:
    """Ensembl protein id (no version) -> gene symbol, from the ``transcript`` lines of a GENCODE GTF."""
    out: dict[str, str] = {}
    with gzip.open(gtf_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if "\ttranscript\t" not in line or "protein_id" not in line:
                continue
            p, n = _PID.search(line), _NAME.search(line)
            if p and n:
                out[p.group(1)] = n.group(1)
    return out


def load_links(path: str | Path, proteins: dict[str, str], *, min_score: int) -> dict[str, Any]:
    """Undirected gene-symbol edges (upper case) with their best combined score, and mapping coverage."""
    edges: dict[tuple[str, str], int] = {}
    seen, mapped = set(), set()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            a, b, s = line.split()
            score = int(s)
            pa, pb = a.split(".", 1)[1], b.split(".", 1)[1]
            seen.add(pa)
            ga, gb = proteins.get(pa), proteins.get(pb)
            if ga:
                mapped.add(pa)
            if score < min_score or not ga or not gb:
                continue
            ga, gb = ga.upper(), gb.upper()
            if ga == gb:
                continue
            key = (ga, gb) if ga < gb else (gb, ga)
            if edges.get(key, 0) < score:
                edges[key] = score
    adj: dict[str, set[str]] = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    return {"edges": edges, "adjacency": dict(adj), "proteins_in_file": len(seen), "proteins_mapped": len(mapped), "min_score": min_score}


def induced(genes: Iterable[str], adj: dict[str, set[str]]) -> list[tuple[str, str]]:
    g = set(genes)
    return sorted({(a, b) if a < b else (b, a) for a in g for b in adj.get(a, ()) if b in g})


def components(genes: Iterable[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    parent = {g: g for g in genes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    groups: dict[str, list[str]] = defaultdict(list)
    for g in parent:
        groups[find(g)].append(g)
    return sorted((sorted(v) for v in groups.values() if len(v) > 1), key=lambda c: (-len(c), c[0]))


def interaction_enrichment(hits: Iterable[str], background: Iterable[str], adj: dict[str, set[str]], *, n_random: int, seed: int, bins: int = 10) -> dict[str, Any]:
    """Edges among ``hits`` against degree-matched random sets from ``background`` (both restricted to genes in the network)."""
    bg = sorted({g for g in background if g in adj})
    in_net = sorted({g for g in hits if g in adj})
    if len(in_net) < 3 or len(bg) < 2 * len(in_net):
        return {"tested": False, "reason": f"{len(in_net)} hit genes in the network and {len(bg)} background genes; need at least 3 and twice as many background",
                "n_hits_in_network": len(in_net), "n_background": len(bg)}
    within_bg = {g: len(adj[g] & set(bg)) for g in bg}
    degrees = np.asarray([within_bg[g] for g in bg])
    edges_bins = np.unique(np.quantile(degrees, np.linspace(0, 1, bins + 1)))
    which = np.clip(np.searchsorted(edges_bins, degrees, side="right") - 1, 0, max(len(edges_bins) - 2, 0))
    pool = defaultdict(list)
    for g, b in zip(bg, which, strict=True):
        pool[int(b)].append(g)
    pos = {g: int(b) for g, b in zip(bg, which, strict=True)}
    need = defaultdict(int)
    for g in in_net:
        need[pos[g]] += 1
    observed = len(induced(in_net, adj))
    rng = np.random.default_rng(seed)
    null = np.empty(n_random, dtype=int)
    for i in range(n_random):
        draw = [g for b, k in need.items() for g in rng.choice(pool[b], size=min(k, len(pool[b])), replace=False)]
        null[i] = len(induced(draw, adj))
    return {"tested": True, "n_hits_in_network": len(in_net), "n_background": len(bg), "observed_edges": observed,
            "expected_edges": float(null.mean()), "null_sd": float(null.std()), "ratio": float(observed / null.mean()) if null.mean() > 0 else None,
            "p": float(((null >= observed).sum() + 1) / (n_random + 1)), "n_random": n_random}


def subnetwork(hits: Iterable[str], adj: dict[str, set[str]], edges: dict[tuple[str, str], int], *, max_nodes: int) -> dict[str, Any]:
    """The induced subnetwork for display: the largest components first, capped at ``max_nodes`` nodes."""
    hit = sorted({g for g in hits if g in adj})
    ind = induced(hit, adj)
    comps = components(hit, ind)
    keep: list[str] = []
    for c in comps:
        if len(keep) + len(c) > max_nodes and keep:
            break
        keep.extend(c[: max_nodes - len(keep)])
    ks = set(keep)
    deg = defaultdict(int)
    for a, b in ind:
        deg[a] += 1
        deg[b] += 1
    shown = [(a, b) for a, b in ind if a in ks and b in ks]
    comp_of = {g: i for i, c in enumerate(comps) for g in c}
    return {"nodes": [{"id": g, "degree": deg[g], "component": comp_of.get(g)} for g in keep],
            "edges": [{"a": a, "b": b, "score": edges.get((a, b), 0)} for a, b in shown],
            "components": [{"size": len(c), "hubs": sorted(c, key=lambda g: -deg[g])[:5]} for c in comps[:10]],
            "n_edges": len(ind), "n_isolated": len([g for g in hit if deg[g] == 0])}
