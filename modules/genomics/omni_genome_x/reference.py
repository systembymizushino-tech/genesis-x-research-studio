"""Parsers for the tier 1 reference sources and the reference-index builder.

The index is one SQLite file holding, for mouse and human:

* genes from GENCODE (Ensembl ID, symbol, chromosome, coordinates, strand, biotype)
* mouse-human orthology classes from MGI
* Gene Ontology terms (go-basic) and gene annotations (GAF, excluding NOT qualifiers)
* Reactome pathways, their hierarchy and Ensembl gene membership
* ageing-related genes from HAGR: GenAge (human and model organisms) and CellAge

Every parser streams its file, so the whole build runs in modest memory. Sources that are
absent are skipped and reported, never invented.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sqlite3
import zipfile
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE genes (species TEXT, gene_id TEXT, symbol TEXT, symbol_upper TEXT, chrom TEXT, start INTEGER, end INTEGER, strand TEXT, biotype TEXT, xref TEXT);
CREATE TABLE orthologs (class_key TEXT, species TEXT, symbol TEXT, symbol_upper TEXT, entrez TEXT, xref TEXT);
CREATE TABLE go_terms (go_id TEXT PRIMARY KEY, name TEXT, namespace TEXT);
CREATE TABLE gene_go (species TEXT, symbol_upper TEXT, go_id TEXT, evidence TEXT);
CREATE TABLE pathways (pathway_id TEXT PRIMARY KEY, name TEXT, species TEXT);
CREATE TABLE pathway_parent (child TEXT, parent TEXT);
CREATE TABLE gene_pathway (species TEXT, gene_id TEXT, pathway_id TEXT);
CREATE TABLE aging (species TEXT, symbol_upper TEXT, symbol TEXT, source TEXT, detail TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""

INDEXES = """
CREATE INDEX genes_symbol ON genes (species, symbol_upper);
CREATE INDEX genes_id ON genes (gene_id);
CREATE INDEX genes_pos ON genes (species, chrom, start);
CREATE INDEX orth_symbol ON orthologs (species, symbol_upper);
CREATE INDEX orth_class ON orthologs (class_key);
CREATE INDEX gene_go_symbol ON gene_go (species, symbol_upper);
CREATE INDEX gene_go_term ON gene_go (go_id);
CREATE INDEX gene_pathway_gene ON gene_pathway (gene_id);
CREATE INDEX gene_pathway_pathway ON gene_pathway (pathway_id);
CREATE INDEX aging_symbol ON aging (species, symbol_upper);
"""

SPECIES = {"mouse": "Mus musculus", "human": "Homo sapiens"}
_ATTR = re.compile(r'(\w+) "([^"]*)"')


def _open_text(path: Path) -> io.TextIOBase:
    if path.suffix == ".gz":
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return path.open("r", encoding="utf-8", errors="replace")


def _zip_member(path: Path, suffixes: tuple[str, ...]) -> Iterator[str]:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(suffixes))
        with z.open(name) as handle:
            yield from io.TextIOWrapper(handle, encoding="utf-8", errors="replace")


# ------------------------------------------------------------------ parsers

def parse_gencode_genes(path: Path, species: str) -> Iterator[tuple]:
    """Gene records of a GENCODE GTF: (species, gene_id, symbol, SYMBOL, chrom, start, end, strand, biotype, xref)."""
    with _open_text(path) as handle:
        for line in handle:
            if line.startswith("#") or "\tgene\t" not in line:
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 9 or cols[2] != "gene":
                continue
            attrs = dict(_ATTR.findall(cols[8]))
            gene_id = attrs.get("gene_id", "").split(".")[0]
            symbol = attrs.get("gene_name") or gene_id
            chrom = cols[0][3:] if cols[0].startswith("chr") else cols[0]
            xref = attrs.get("mgi_id") or attrs.get("hgnc_id") or ""
            yield (species, gene_id, symbol, symbol.upper(), chrom, int(cols[3]), int(cols[4]), cols[6], attrs.get("gene_type", ""), xref)


def parse_mgi_orthologs(path: Path) -> Iterator[tuple]:
    """MGI HOM_MouseHumanSequence.rpt rows: (class_key, species, symbol, SYMBOL, entrez, xref)."""
    with _open_text(path) as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            organism = (row.get("Common Organism Name") or "").lower()
            species = "mouse" if organism.startswith("mouse") else "human" if organism.startswith("human") else None
            symbol = row.get("Symbol") or ""
            if not species or not symbol:
                continue
            xref = row.get("Mouse MGI ID") or row.get("HGNC ID") or ""
            yield (row.get("DB Class Key", ""), species, symbol, symbol.upper(), row.get("EntrezGene ID", ""), xref)


def parse_go_terms(path: Path) -> Iterator[tuple]:
    """Non-obsolete terms of an OBO file: (go_id, name, namespace)."""
    term: dict[str, str] = {}
    in_term = False
    with _open_text(path) as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("["):
                if in_term and term.get("id", "").startswith("GO:") and term.get("is_obsolete") != "true":
                    yield (term["id"], term.get("name", ""), term.get("namespace", ""))
                in_term = line == "[Term]"
                term = {}
                continue
            if in_term and ": " in line:
                key, value = line.split(": ", 1)
                if key in ("id", "name", "namespace", "is_obsolete"):
                    term.setdefault(key, value)
        if in_term and term.get("id", "").startswith("GO:") and term.get("is_obsolete") != "true":
            yield (term["id"], term.get("name", ""), term.get("namespace", ""))


def parse_gaf(path: Path, species: str) -> Iterator[tuple]:
    """GO annotations from a GAF 2.x file, excluding negated (NOT) ones: (species, SYMBOL, go_id, evidence)."""
    seen: set[tuple[str, str]] = set()
    with _open_text(path) as handle:
        for line in handle:
            if line.startswith("!"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 9 or "NOT" in cols[3].upper().split("|"):
                continue
            key = (cols[2].upper(), cols[4])
            if key in seen:
                continue
            seen.add(key)
            yield (species, key[0], key[1], cols[6])


def parse_reactome_pathways(path: Path) -> Iterator[tuple]:
    with _open_text(path) as handle:
        for line in handle:
            cols = line.rstrip("\n").split("\t")
            if len(cols) >= 3 and cols[2] in SPECIES.values():
                yield (cols[0], cols[1], cols[2])


def parse_reactome_hierarchy(path: Path) -> Iterator[tuple]:
    with _open_text(path) as handle:
        for line in handle:
            cols = line.rstrip("\n").split("\t")
            if len(cols) >= 2 and (cols[0].startswith(("R-MMU-", "R-HSA-"))):
                yield (cols[1], cols[0])  # (child, parent)


def parse_reactome_genes(path: Path) -> Iterator[tuple]:
    """Ensembl gene to (lowest-level) pathway, for mouse and human: (species, gene_id, pathway_id)."""
    seen: set[tuple[str, str]] = set()
    with _open_text(path) as handle:
        for line in handle:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 6:
                continue
            if cols[5] == "Mus musculus" and cols[0].startswith("ENSMUSG"):
                species = "mouse"
            elif cols[5] == "Homo sapiens" and cols[0].startswith("ENSG"):
                species = "human"
            else:
                continue
            key = (cols[0], cols[1])
            if key not in seen:
                seen.add(key)
                yield (species, cols[0], cols[1])


def parse_genage_human(path: Path) -> Iterator[tuple]:
    for row in csv.DictReader(_zip_member(path, (".csv",))):
        symbol = (row.get("symbol") or "").strip()
        if symbol:
            yield ("human", symbol.upper(), symbol, "GenAge human", f"Evidence: {row.get('why', '').strip() or 'n/a'}")


def parse_genage_models(path: Path) -> Iterator[tuple]:
    for row in csv.DictReader(_zip_member(path, (".csv",))):
        if (row.get("organism") or "").strip() != "Mus musculus":
            continue
        symbol = (row.get("symbol") or "").strip()
        if symbol:
            detail = ", ".join(x for x in ((row.get("longevity influence") or "").strip(), (row.get("lifespan effect") or "").strip() and f"lifespan {row['lifespan effect'].strip().lower()}") if x)
            yield ("mouse", symbol.upper(), symbol, "GenAge model organisms", detail or "longevity gene in mice")


def parse_cellage(path: Path) -> Iterator[tuple]:
    for row in csv.DictReader(_zip_member(path, (".tsv", ".txt")), delimiter="\t"):
        symbol = (row.get("Gene symbol") or "").strip()
        if symbol:
            yield ("human", symbol.upper(), symbol, "CellAge", f"{(row.get('Senescence Effect') or '').strip()} senescence ({(row.get('Type of senescence') or '').strip()})")


def parse_cellage_signatures(path: Path) -> Iterator[tuple]:
    for row in csv.DictReader(_zip_member(path, (".csv",)), delimiter=";"):
        symbol = (row.get("gene_symbol") or "").strip()
        if symbol:
            over, under = (row.get("ovevrexp") or "0").strip(), (row.get("underexp") or "0").strip()
            yield ("human", symbol.upper(), symbol, "CellAge signatures", f"over-expressed in {over}, under-expressed in {under} senescence signatures")


# ------------------------------------------------------------------ builder

#: source key -> (registered dataset name, table, parser)
SOURCES: dict[str, tuple[str, str, Callable[..., Iterator[tuple]]]] = {
    "gencode_mouse": ("gencode_mouse_m39", "genes", lambda p: parse_gencode_genes(p, "mouse")),
    "gencode_human": ("gencode_human_v50", "genes", lambda p: parse_gencode_genes(p, "human")),
    "orthologs": ("mgi_mouse_human_orthologs", "orthologs", parse_mgi_orthologs),
    "go_terms": ("go_basic", "go_terms", parse_go_terms),
    "go_mouse": ("go_annotations_mouse", "gene_go", lambda p: parse_gaf(p, "mouse")),
    "go_human": ("go_annotations_human", "gene_go", lambda p: parse_gaf(p, "human")),
    "reactome_pathways": ("reactome_pathways", "pathways", parse_reactome_pathways),
    "reactome_hierarchy": ("reactome_hierarchy", "pathway_parent", parse_reactome_hierarchy),
    "reactome_genes": ("reactome_ensembl", "gene_pathway", parse_reactome_genes),
    "genage_human": ("genage_human", "aging", parse_genage_human),
    "genage_models": ("genage_models", "aging", parse_genage_models),
    "cellage": ("cellage_genes", "aging", parse_cellage),
    "cellage_signatures": ("cellage_signatures", "aging", parse_cellage_signatures),
}

REQUIRED = ("gencode_mouse",)


def build_index(paths: dict[str, Path], out: Path, *, provenance: dict[str, Any] | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    """Build the reference index at ``out`` from the given source files (keys of ``SOURCES``)."""
    missing_required = [k for k in REQUIRED if k not in paths]
    if missing_required:
        raise ValueError(f"Required reference sources missing: {missing_required}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;" + SCHEMA)
        counts: dict[str, int] = {}
        for key, (_dataset, table, parser) in SOURCES.items():
            path = paths.get(key)
            if path is None:
                log(f"skipped {key}: source not available")
                continue
            columns = con.execute(f"SELECT * FROM {table} LIMIT 0").description
            placeholders = ",".join("?" * len(columns))
            sql = f"INSERT OR IGNORE INTO {table} VALUES ({placeholders})"
            n = 0
            batch: list[tuple] = []
            for row in parser(path):
                batch.append(row)
                if len(batch) >= 20000:
                    con.executemany(sql, batch)
                    n += len(batch)
                    batch.clear()
            if batch:
                con.executemany(sql, batch)
                n += len(batch)
            counts[key] = n
            log(f"{key}: {n:,} rows from {path.name}")
        con.executescript(INDEXES)
        meta = {
            "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "counts": counts,
            "skipped": [k for k in SOURCES if k not in paths],
            "provenance": provenance or {},
        }
        con.executemany("INSERT INTO meta VALUES (?, ?)", [(k, json.dumps(v)) for k, v in meta.items()])
        con.commit()
    finally:
        con.close()
    tmp.replace(out)
    return meta
