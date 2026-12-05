"""The Aging Mechanism Atlas: the hallmarks of ageing, from gene sets to evidence to interventions.

Twelve hallmarks (Lopez-Otin et al., Cell 2023). Each is defined by named Gene Ontology terms, looked
up by exact name in the registered GO release and expanded to every descendant (is_a and part_of);
a name that is missing from the release is reported, never guessed. For each hallmark the atlas lays
the platform's evidence side by side:

1. **genes**: mouse genes annotated to the hallmark's terms (the reference index's GO annotations);
2. **curated ageing genes**: how many are GenAge (human or model organism) or CellAge genes, via MGI orthologs;
3. **human genetics**: genes with a significant longevity association in LongevityMap;
4. **AGE-X**: genes selected in every fold of the gene-stability audit;
5. **expression with age**: the hallmark's donor-level score against age in each tissue and cell type
   (``genesets.py``), with its random-set calibration, and the count of the hallmark's genes that
   differ significantly between the oldest and youngest donors (``genomics.pseudobulk_de``);
6. **interventions**: DrugAge compounds that bind one of the hallmark's human genes in Hetionet
   (compound-binds-gene edges, matched to DrugAge by exact compound name), with their lifespan results.

Dysbiosis has no host gene set and no microbiome data on the platform, so it is listed with no source.
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

HALLMARKS: list[dict[str, Any]] = [
    {"id": "genomic_instability", "title": "Genomic instability", "group": "primary", "go": ["DNA repair"]},
    {"id": "telomere_attrition", "title": "Telomere attrition", "group": "primary", "go": ["telomere maintenance"]},
    {"id": "epigenetic_alterations", "title": "Epigenetic alterations", "group": "primary", "go": ["chromatin remodeling"]},
    {"id": "loss_of_proteostasis", "title": "Loss of proteostasis", "group": "primary", "go": ["protein folding", "proteasome-mediated ubiquitin-dependent protein catabolic process", "response to unfolded protein"]},
    {"id": "disabled_macroautophagy", "title": "Disabled macroautophagy", "group": "primary", "go": ["macroautophagy"]},
    {"id": "deregulated_nutrient_sensing", "title": "Deregulated nutrient sensing", "group": "antagonistic", "go": ["insulin receptor signaling pathway", "insulin-like growth factor receptor signaling pathway", "TOR signaling"]},
    {"id": "mitochondrial_dysfunction", "title": "Mitochondrial dysfunction", "group": "antagonistic", "go": ["aerobic respiration", "mitochondrion organization"]},
    {"id": "cellular_senescence", "title": "Cellular senescence", "group": "antagonistic", "go": ["cellular senescence"], "cellage": True},
    {"id": "stem_cell_exhaustion", "title": "Stem cell exhaustion", "group": "integrative", "go": ["stem cell population maintenance"]},
    {"id": "altered_intercellular_communication", "title": "Altered intercellular communication", "group": "integrative", "go": ["cell-cell signaling"]},
    {"id": "chronic_inflammation", "title": "Chronic inflammation", "group": "integrative", "go": ["inflammatory response"]},
    {"id": "dysbiosis", "title": "Dysbiosis", "group": "integrative", "go": [], "no_source": "Needs microbiome data, which the platform does not hold; no host gene set stands in for it."},
]


def _zip_rows(path: Path, suffix: str, delimiter: str = ",") -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(suffix))
        text = z.read(name).decode("utf-8", errors="replace")
    return list(csv.DictReader(io.StringIO(text), delimiter=delimiter))


def drugage(path: Path) -> dict[str, dict[str, Any]]:
    """DrugAge compounds by upper-case name: experiments, species and lifespan changes."""
    out: dict[str, dict[str, Any]] = {}
    for r in _zip_rows(path, ".csv"):
        name = (r.get("compound_name") or "").strip()
        if not name:
            continue
        c = out.setdefault(name.upper(), {"name": name, "experiments": 0, "species": set(), "avg_changes": [], "significant_positive": 0, "itp": False})
        c["experiments"] += 1
        c["species"].add((r.get("species") or "").strip())
        try:
            change = float(r.get("avg_lifespan_change_percent") or "nan")
        except ValueError:
            change = float("nan")
        if change == change:
            c["avg_changes"].append(change)
            if change > 0 and (r.get("avg_lifespan_significance") or "").strip().upper() in ("S", "SIGNIFICANT", "YES"):
                c["significant_positive"] += 1
        c["itp"] = c["itp"] or (r.get("ITP") or "").strip().lower() == "yes"
    for c in out.values():
        ch = sorted(c.pop("avg_changes"))
        c["median_avg_lifespan_change"] = ch[len(ch) // 2] if ch else None
        c["species"] = sorted(s for s in c["species"] if s)
    return out


def longevitymap_genes(path: Path) -> set[str]:
    """Human genes with at least one significant longevity association in LongevityMap."""
    from modules.domain_02_age_x.genesets import parse_human_symbols

    genes = set()
    for r in _zip_rows(path, ".csv"):
        if (r.get("Association") or "").strip().lower() == "significant":
            genes.update(g.upper() for g in parse_human_symbols(r.get("Gene(s)") or ""))
    return genes


def cellage_sets(cellage: Path, signatures: Path, secreted: set[str] | None) -> dict[str, set[str]]:
    """Human senescence gene sets: CellAge inducers and inhibitors, the meta-analysis signatures, and SASP (over-expressed and secreted)."""
    sets: dict[str, set[str]] = {"cellage_inducers": set(), "cellage_inhibitors": set(), "senescence_up": set(), "senescence_down": set()}
    for r in _zip_rows(cellage, ".tsv", "\t"):
        sym = (r.get("Gene symbol") or "").strip().upper()
        effect = (r.get("Senescence Effect") or "").strip().lower()
        if sym and effect.startswith("induce"):
            sets["cellage_inducers"].add(sym)
        elif sym and effect.startswith("inhibit"):
            sets["cellage_inhibitors"].add(sym)
    for r in _zip_rows(signatures, ".csv", ";"):
        sym = (r.get("gene_symbol") or "").strip().upper()
        try:
            over, under, p = int(r.get("ovevrexp") or 0), int(r.get("underexp") or 0), float(r.get("p_value") or 1)
        except ValueError:
            continue
        if sym and p < 0.05:
            if over > under:
                sets["senescence_up"].add(sym)
            elif under > over:
                sets["senescence_down"].add(sym)
    if secreted is not None:
        sets["sasp"] = sets["senescence_up"] & secreted
    return sets


def hpa_secreted(path: Path) -> set[str]:
    """Human genes whose protein the Human Protein Atlas annotates as secreted (any 'Secreted ...' secretome location)."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".tsv"))
        with z.open(name) as handle:
            reader = csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8"), delimiter="\t")
            return {r["Gene"].upper() for r in reader if (r.get("Secretome location") or "").lower().startswith("secreted")}


def human_to_mouse(index, human: Iterable[str]) -> dict[str, set[str]]:
    """Mouse orthologs (upper-case symbols) of human symbols, through MGI homology classes."""
    out: dict[str, set[str]] = {}
    human = sorted(set(human))
    con = index.con
    for i in range(0, len(human), 500):
        chunk = human[i:i + 500]
        q = ",".join("?" * len(chunk))
        for r in con.execute(f"SELECT o1.symbol_upper AS h, o2.symbol_upper AS m FROM orthologs o1 JOIN orthologs o2 ON o1.class_key = o2.class_key "
                             f"WHERE o1.species = 'human' AND o2.species = 'mouse' AND o1.symbol_upper IN ({q})", chunk):
            out.setdefault(r["h"], set()).add(r["m"])
    return out


def mouse_to_human(index, mouse: Iterable[str]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    mouse = sorted(set(mouse))
    for i in range(0, len(mouse), 500):
        chunk = mouse[i:i + 500]
        q = ",".join("?" * len(chunk))
        for r in index.con.execute(f"SELECT o1.symbol_upper AS m, o2.symbol_upper AS h FROM orthologs o1 JOIN orthologs o2 ON o1.class_key = o2.class_key "
                                   f"WHERE o1.species = 'mouse' AND o2.species = 'human' AND o1.symbol_upper IN ({q})", chunk):
            out.setdefault(r["m"], set()).add(r["h"])
    return out


def go_genes(index, go_ids: set[str]) -> set[str]:
    ids = sorted(go_ids)
    genes: set[str] = set()
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        q = ",".join("?" * len(chunk))
        genes.update(r["symbol_upper"] for r in index.con.execute(f"SELECT DISTINCT symbol_upper FROM gene_go WHERE species = 'mouse' AND go_id IN ({q})", chunk))
    return genes


def aging_genes(index) -> dict[str, set[str]]:
    """Mouse symbols that are GenAge (human or model) or CellAge genes, by source, through orthologs where needed."""
    out: dict[str, set[str]] = {}
    for g in index.aging_genes("mouse"):
        for source in g.get("sources", []):
            out.setdefault(str(source).split(" (via")[0], set()).add(str(g["symbol"]).upper())
    return out


def compounds_for_genes(graph, human_genes: Iterable[str], drugs: dict[str, dict[str, Any]], limit: int = 12) -> dict[str, Any]:
    """Hetionet compounds that bind any of the human genes, with DrugAge results for those DrugAge lists by exact name."""
    names = sorted({g.upper() for g in human_genes})
    binders: dict[str, dict[str, Any]] = {}
    for i in range(0, len(names), 400):
        chunk = names[i:i + 400]
        q = ",".join("?" * len(chunk))
        rows = graph.con.execute(
            f"SELECT c.id AS cid, c.name AS cname, g.name AS gname FROM nodes g JOIN edges e ON e.target = g.id AND e.metaedge = 'CbG' "
            f"JOIN nodes c ON c.id = e.source WHERE g.kind = 'Gene' AND g.name_upper IN ({q})", chunk)
        for r in rows:
            b = binders.setdefault(r["cid"], {"compound": r["cname"], "hetionet_id": r["cid"], "genes": set()})
            b["genes"].add(r["gname"])
    matched = []
    for b in binders.values():
        d = drugs.get(b["compound"].upper())
        if d:
            matched.append({"compound": b["compound"], "hetionet_id": b["hetionet_id"], "binds": sorted(b["genes"])[:8], "n_genes_bound": len(b["genes"]),
                            "drugage_experiments": d["experiments"], "species": d["species"], "median_avg_lifespan_change": d["median_avg_lifespan_change"],
                            "significant_positive": d["significant_positive"], "itp": d["itp"]})
    matched.sort(key=lambda m: (-m["significant_positive"], -m["drugage_experiments"], m["compound"]))
    return {"binders": len(binders), "in_drugage": len(matched), "compounds": matched[:limit]}
