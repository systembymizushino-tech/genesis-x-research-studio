"""Metadata harmonisation and dataset compatibility.

Datasets from different releases spell the same thing differently ("18 month-old stage" and
"18-month-old stage"), use symbols or Ensembl identifiers, and may share animals. This module:

* parses developmental-stage labels into months, keeping an open upper bound ("and over") explicit;
* maps cell-type labels to Cell Ontology identifiers by exact name or exact synonym (no fuzzy matching);
* profiles each registered single-cell dataset from its metadata only (no expression is loaded);
* checks pairs of datasets against stated requirements for three uses: pooling for a joint analysis,
  independent replication, and paired cross-tissue analysis of the same donors. Each requirement is
  met, unmet or not checkable, with its reason; there is no weighted score.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

UNIT_MONTHS = {"day": 1 / 30.4375, "week": 7 / 30.4375, "month": 1.0, "year": 12.0}
STAGE = re.compile(r"(\d+(?:\.\d+)?)\s*-?\s*(day|week|month|year)s?(?:[- ]old)?", re.IGNORECASE)


def parse_stage(label: str) -> dict[str, Any]:
    """``'20 month-old stage and over'`` -> ``{'months': 20, 'open_upper': True, 'canonical': '20+ months'}``."""
    text = str(label).strip()
    m = STAGE.search(text)
    if not m:
        return {"source": text, "months": None, "open_upper": False, "canonical": None}
    months = float(m.group(1)) * UNIT_MONTHS[m.group(2).lower()]
    months = round(months, 2)
    open_upper = bool(re.search(r"and over|or older|\+", text, re.IGNORECASE))
    shown = f"{months:g}"
    return {"source": text, "months": months, "open_upper": open_upper, "canonical": f"{shown}+ months" if open_upper else f"{shown} months"}


def load_cell_ontology(path: str | Path) -> dict[str, str]:
    """Exact names and EXACT synonyms of non-obsolete CL terms, lower-cased, to their ids."""
    index: dict[str, str] = {}
    term: dict[str, Any] = {}

    def flush() -> None:
        if term.get("id", "").startswith("CL:") and not term.get("obsolete"):
            for name in [term.get("name")] + term.get("synonyms", []):
                if name:
                    index.setdefault(name.lower(), term["id"])

    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line == "[Term]" or line.startswith("[Typedef]"):
                flush()
                term = {} if line == "[Term]" else {"id": ""}
            elif line.startswith("id: "):
                term["id"] = line[4:]
            elif line.startswith("name: "):
                term["name"] = line[6:]
            elif line.startswith("synonym: ") and " EXACT" in line:
                term.setdefault("synonyms", []).append(line.split('"')[1])
            elif line.startswith("is_obsolete: true"):
                term["obsolete"] = True
    flush()
    return index


def map_cell_types(labels: Iterable[str], ontology: dict[str, str] | None) -> list[dict[str, Any]]:
    out = []
    for label in sorted(set(str(x) for x in labels)):
        cl = ontology.get(label.lower()) if ontology else None
        out.append({"label": label, "cl_id": cl, "method": "exact name or exact synonym" if cl else ("no ontology registered" if ontology is None else "not found")})
    return out


def organism_from_ids(ids: Sequence[str]) -> str | None:
    sample = [str(x) for x in ids[:200]]
    if sample and all(s.startswith("ENSMUSG") for s in sample):
        return "Mus musculus"
    if sample and all(s.startswith("ENSG") for s in sample):
        return "Homo sapiens"
    return None


def profile_h5ad(path: str | Path, *, label_column: str = "development_stage", group_column: str = "donor_id", cell_type_column: str = "cell_type",
                 id_column: str = "feature_id") -> dict[str, Any]:
    """Metadata profile of an H5AD, read in backed mode so the expression matrix is never loaded."""
    import anndata as ad

    a = ad.read_h5ad(path, backed="r")
    try:
        obs = a.obs
        ids = a.var[id_column].astype(str).tolist() if id_column in a.var.columns else a.var_names.astype(str).tolist()

        def present(col: str) -> list[str]:
            return sorted(obs[col].astype(str).unique().tolist()) if col in obs.columns else []

        stages = [parse_stage(s) for s in present(label_column)]
        donors = present(group_column)
        donor_stage = {}
        if group_column in obs.columns and label_column in obs.columns:
            for d, s in obs[[group_column, label_column]].astype(str).drop_duplicates().itertuples(index=False):
                donor_stage.setdefault(d, set()).add(parse_stage(s)["canonical"])
        primary = present("is_primary_data")
        return {
            "n_cells": int(a.n_obs), "n_features": int(a.n_vars), "organism": organism_from_ids(ids), "feature_ids": ids,
            "assays": present("assay"), "tissues": present("tissue"), "census_dataset_ids": present("dataset_id"),
            "is_primary_data": primary, "sexes": present("sex"), "stages": stages, "donors": donors,
            "donor_stage": {d: sorted(v) for d, v in donor_stage.items()}, "cell_types": present(cell_type_column),
            "columns": {"label": label_column in obs.columns, "group": group_column in obs.columns, "cell_type": cell_type_column in obs.columns},
        }
    finally:
        if getattr(a, "file", None) is not None:
            a.file.close()


def _req(id_: str, text: str, status: str, detail: str) -> dict[str, str]:
    return {"id": id_, "text": text, "status": status, "detail": detail}


def compare(a: dict[str, Any], b: dict[str, Any], *, min_gene_overlap: float = 0.9) -> dict[str, Any]:
    """Requirements for pooling, independent replication and paired cross-tissue analysis of two profiles."""
    ga, gb = set(a["feature_ids"]), set(b["feature_ids"])
    jaccard = len(ga & gb) / max(len(ga | gb), 1)
    stages_a = {s["canonical"] for s in a["stages"] if s["canonical"]}
    stages_b = {s["canonical"] for s in b["stages"] if s["canonical"]}
    shared_stages = sorted(stages_a & stages_b, key=lambda s: float(s.split()[0].rstrip("+")))
    shared_donors = sorted(set(a["donors"]) & set(b["donors"]))
    shared_types = sorted(set(a["cell_types"]) & set(b["cell_types"]))
    shared_source = sorted(set(a["census_dataset_ids"]) & set(b["census_dataset_ids"]))
    uses_a, uses_b = set(a.get("permitted_uses", [])), set(b.get("permitted_uses", []))
    unknown_org = a["organism"] is None or b["organism"] is None
    reqs = {
        "organism": _req("organism", "Same organism", "not_checkable" if unknown_org else ("met" if a["organism"] == b["organism"] else "unmet"),
                         f"{a['organism'] or 'unknown'} and {b['organism'] or 'unknown'}"),
        "genes": _req("genes", f"Gene identifiers overlap by at least {min_gene_overlap:.0%} (Jaccard of Ensembl ids)", "met" if jaccard >= min_gene_overlap else "unmet",
                      f"{len(ga & gb):,} shared of {len(ga | gb):,} ({jaccard:.1%})"),
        "assay": _req("assay", "Same assay", "met" if set(a["assays"]) == set(b["assays"]) and a["assays"] else "unmet",
                      f"{', '.join(a['assays']) or 'unknown'} and {', '.join(b['assays']) or 'unknown'}"),
        "stages": _req("stages", "At least two age stages in common after harmonisation", "met" if len(shared_stages) >= 2 else "unmet",
                       f"shared: {', '.join(shared_stages) or 'none'}"),
        "cell_types": _req("cell_types", "At least one cell type in common", "met" if shared_types else "unmet", f"{len(shared_types)} shared"),
        "donors_distinct": _req("donors_distinct", "No donor appears in both", "met" if not shared_donors else "unmet",
                                f"{len(shared_donors)} shared donor ids" + (f" ({', '.join(shared_donors[:6])}{'...' if len(shared_donors) > 6 else ''})" if shared_donors else "")),
        "donors_shared": _req("donors_shared", "At least three donors appear in both", "met" if len(shared_donors) >= 3 else "unmet", f"{len(shared_donors)} shared"),
        "source_distinct": _req("source_distinct", "Different source collections", "met" if not shared_source else "unmet",
                                "same CELLxGENE dataset" if shared_source else "different CELLxGENE datasets"),
        "uses": _req("uses", "Permitted uses overlap", "met" if uses_a & uses_b else ("not_checkable" if not (uses_a and uses_b) else "unmet"),
                     ", ".join(sorted(uses_a & uses_b)) or "none in common"),
    }
    uses = {
        "pool": ["organism", "genes", "stages", "uses"],
        "independent_replication": ["organism", "genes", "stages", "cell_types", "donors_distinct", "source_distinct", "uses"],
        "paired_cross_tissue": ["organism", "genes", "stages", "donors_shared", "uses"],
    }
    verdicts = {}
    for use, ids in uses.items():
        unmet = [reqs[i] for i in ids if reqs[i]["status"] == "unmet"]
        unknown = [reqs[i] for i in ids if reqs[i]["status"] == "not_checkable"]
        verdicts[use] = {"ok": not unmet and not unknown, "unmet": [r["id"] for r in unmet], "not_checkable": [r["id"] for r in unknown], "requirements": ids}
    return {"requirements": list(reqs.values()), "uses": verdicts, "shared_stages": shared_stages, "shared_donors": shared_donors,
            "shared_cell_types": shared_types, "gene_jaccard": jaccard}
