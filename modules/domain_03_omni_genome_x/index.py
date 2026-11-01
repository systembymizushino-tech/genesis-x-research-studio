"""Read-only queries over the reference index (see ``reference.build_index``)."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections import defaultdict
from pathlib import Path
from typing import Any

MOUSE_CHROMS = [str(i) for i in range(1, 20)] + ["X", "Y", "M"]
HUMAN_CHROMS = [str(i) for i in range(1, 23)] + ["X", "Y", "M"]


def chrom_order(species: str) -> list[str]:
    return MOUSE_CHROMS if species == "mouse" else HUMAN_CHROMS


class ReferenceIndex:
    """Thin, read-only wrapper; every method returns plain JSON-ready data.

    The API serves requests from a thread pool, and one SQLite connection must not be used by two
    threads at once, so each thread gets its own read-only connection.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._local = threading.local()
        self._connections: list[sqlite3.Connection] = []
        self._lock = threading.Lock()

    @property
    def con(self) -> sqlite3.Connection:
        con = getattr(self._local, "con", None)
        if con is None:
            con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, check_same_thread=False)
            con.row_factory = sqlite3.Row
            self._local.con = con
            with self._lock:
                self._connections.append(con)
        return con

    def close(self) -> None:
        with self._lock:
            for con in self._connections:
                con.close()
            self._connections.clear()
        self._local = threading.local()

    # -------------------------------------------------------------- overview

    def meta(self) -> dict[str, Any]:
        return {row["key"]: json.loads(row["value"]) for row in self.con.execute("SELECT key, value FROM meta")}

    def chromosomes(self, species: str = "mouse", bin_mb: float = 2.0) -> list[dict[str, Any]]:
        """Per chromosome: annotated span (last gene end), gene counts and protein-coding gene density per bin."""
        rows = {
            r["chrom"]: dict(r)
            for r in self.con.execute(
                "SELECT chrom, MAX(end) AS span, COUNT(*) AS genes, SUM(biotype = 'protein_coding') AS protein_coding FROM genes WHERE species = ? GROUP BY chrom",
                (species,),
            )
        }
        size = int(bin_mb * 1_000_000)
        density: dict[str, dict[int, int]] = defaultdict(dict)
        for r in self.con.execute(
            "SELECT chrom, start / ? AS b, COUNT(*) AS n FROM genes WHERE species = ? AND biotype = 'protein_coding' GROUP BY chrom, b", (size, species)
        ):
            density[r["chrom"]][int(r["b"])] = int(r["n"])
        out = []
        for chrom in chrom_order(species):
            if chrom not in rows:
                continue
            r = rows[chrom]
            bins = int(r["span"] // size) + 1
            out.append({
                "chrom": chrom,
                "span": int(r["span"]),
                "genes": int(r["genes"]),
                "protein_coding": int(r["protein_coding"] or 0),
                "bin_size": size,
                "density": [density[chrom].get(i, 0) for i in range(bins)],
            })
        return out

    # -------------------------------------------------------------- genes

    def search(self, query: str, species: str = "mouse", limit: int = 20) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        if re.fullmatch(r"ENS(MUS)?G\d+(\.\d+)?", q, flags=re.I):
            rows = self.con.execute("SELECT * FROM genes WHERE gene_id = ? LIMIT ?", (q.split(".")[0].upper(), limit))
        else:
            rows = self.con.execute(
                "SELECT * FROM genes WHERE species = ? AND symbol_upper LIKE ? "
                "ORDER BY symbol_upper = ? DESC, biotype = 'protein_coding' DESC, length(symbol) LIMIT ?",
                (species, q.upper() + "%", q.upper(), limit),
            )
        return [self._gene_row(r) for r in rows]

    def _gene_row(self, r: sqlite3.Row) -> dict[str, Any]:
        return {"species": r["species"], "gene_id": r["gene_id"], "symbol": r["symbol"], "chrom": r["chrom"], "start": r["start"], "end": r["end"],
                "strand": r["strand"], "biotype": r["biotype"], "xref": r["xref"] or None}

    def find(self, query: str, species: str = "mouse") -> dict[str, Any] | None:
        q = query.strip()
        if q.upper().startswith("ENS"):
            row = self.con.execute("SELECT * FROM genes WHERE gene_id = ? ORDER BY chrom LIMIT 1", (q.split(".")[0].upper(),)).fetchone()
        else:
            row = self.con.execute(
                "SELECT * FROM genes WHERE species = ? AND symbol_upper = ? ORDER BY biotype = 'protein_coding' DESC, length(chrom) LIMIT 1", (species, q.upper())
            ).fetchone()
        return self._gene_row(row) if row else None

    def orthologs(self, symbol: str, species: str) -> list[dict[str, Any]]:
        other = "human" if species == "mouse" else "mouse"
        rows = self.con.execute(
            "SELECT DISTINCT o2.symbol, o2.entrez, o2.xref FROM orthologs o1 JOIN orthologs o2 ON o1.class_key = o2.class_key "
            "WHERE o1.species = ? AND o1.symbol_upper = ? AND o2.species = ?",
            (species, symbol.upper(), other),
        )
        return [{"species": other, "symbol": r["symbol"], "entrez": r["entrez"] or None, "xref": r["xref"] or None} for r in rows]

    def go_terms(self, symbol: str, species: str, limit: int = 60) -> dict[str, list[dict[str, str]]]:
        grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
        for r in self.con.execute(
            "SELECT DISTINCT t.go_id, t.name, t.namespace FROM gene_go g JOIN go_terms t ON t.go_id = g.go_id WHERE g.species = ? AND g.symbol_upper = ? ORDER BY t.name LIMIT ?",
            (species, symbol.upper(), limit),
        ):
            grouped[r["namespace"]].append({"id": r["go_id"], "name": r["name"]})
        return dict(grouped)

    def pathways(self, gene_id: str, limit: int = 40) -> list[dict[str, str]]:
        return [
            {"id": r["pathway_id"], "name": r["name"] or r["pathway_id"]}
            for r in self.con.execute(
                "SELECT DISTINCT g.pathway_id, p.name FROM gene_pathway g LEFT JOIN pathways p ON p.pathway_id = g.pathway_id WHERE g.gene_id = ? ORDER BY p.name LIMIT ?",
                (gene_id, limit),
            )
        ]

    def aging_annotations(self, symbol: str, species: str) -> list[dict[str, str]]:
        """Direct HAGR entries for the gene, plus entries of its orthologs (marked as such)."""
        out = [{"source": r["source"], "detail": r["detail"], "via": None} for r in self.con.execute(
            "SELECT source, detail FROM aging WHERE species = ? AND symbol_upper = ?", (species, symbol.upper()))]
        for o in self.orthologs(symbol, species):
            for r in self.con.execute("SELECT source, detail FROM aging WHERE species = ? AND symbol_upper = ?", (o["species"], o["symbol"].upper())):
                out.append({"source": r["source"], "detail": r["detail"], "via": f"{o['species']} ortholog {o['symbol']}"})
        return out

    def gene_detail(self, query: str, species: str = "mouse") -> dict[str, Any] | None:
        gene = self.find(query, species)
        if gene is None:
            return None
        return gene | {
            "orthologs": self.orthologs(gene["symbol"], gene["species"]),
            "go": self.go_terms(gene["symbol"], gene["species"]),
            "pathways": self.pathways(gene["gene_id"]),
            "aging": self.aging_annotations(gene["symbol"], gene["species"]),
        }

    def positions(self, symbols: list[str], species: str = "mouse") -> list[dict[str, Any]]:
        out = []
        for s in symbols:
            g = self.find(s, species)
            out.append(g if g else {"symbol": s, "species": species, "chrom": None})
        return out

    # -------------------------------------------------------------- ageing genes and gene sets

    def aging_genes(self, species: str = "mouse") -> list[dict[str, Any]]:
        """Ageing-related genes placed on ``species``' genome: direct entries plus orthologs of the other species' entries."""
        sources: dict[str, set[str]] = defaultdict(set)
        for r in self.con.execute("SELECT symbol_upper, source FROM aging WHERE species = ?", (species,)):
            sources[r["symbol_upper"]].add(r["source"])
        other = "human" if species == "mouse" else "mouse"
        for r in self.con.execute(
            "SELECT DISTINCT o2.symbol_upper AS target, a.source FROM aging a JOIN orthologs o1 ON o1.species = a.species AND o1.symbol_upper = a.symbol_upper "
            "JOIN orthologs o2 ON o2.class_key = o1.class_key AND o2.species = ? WHERE a.species = ?",
            (species, other),
        ):
            sources[r["target"]].add(f"{r['source']} (via {other} ortholog)")
        out = []
        for symbol_upper, srcs in sources.items():
            row = self.con.execute(
                "SELECT * FROM genes WHERE species = ? AND symbol_upper = ? ORDER BY biotype = 'protein_coding' DESC LIMIT 1", (species, symbol_upper)
            ).fetchone()
            if row:
                out.append(self._gene_row(row) | {"sources": sorted(srcs)})
        return sorted(out, key=lambda g: (chrom_order(species).index(g["chrom"]) if g["chrom"] in chrom_order(species) else 99, g["start"]))

    def gene_sets(self, collection: str, species: str = "mouse") -> dict[str, tuple[str, set[str]]]:
        """{set_id: (name, {SYMBOL, ...})} for go_bp, go_mf, go_cc, reactome, genage, cellage."""
        sets: dict[str, tuple[str, set[str]]] = {}
        if collection.startswith("go_"):
            namespace = {"go_bp": "biological_process", "go_mf": "molecular_function", "go_cc": "cellular_component"}[collection]
            for r in self.con.execute(
                "SELECT g.go_id, t.name, g.symbol_upper FROM gene_go g JOIN go_terms t ON t.go_id = g.go_id WHERE g.species = ? AND t.namespace = ?", (species, namespace)
            ):
                sets.setdefault(r["go_id"], (r["name"], set()))[1].add(r["symbol_upper"])
        elif collection == "reactome":
            for r in self.con.execute(
                "SELECT gp.pathway_id, p.name, g.symbol_upper FROM gene_pathway gp JOIN genes g ON g.gene_id = gp.gene_id AND g.species = gp.species "
                "LEFT JOIN pathways p ON p.pathway_id = gp.pathway_id WHERE gp.species = ?",
                (species,),
            ):
                sets.setdefault(r["pathway_id"], (r["name"] or r["pathway_id"], set()))[1].add(r["symbol_upper"])
        elif collection in ("genage", "cellage"):
            wanted = ("GenAge human", "GenAge model organisms") if collection == "genage" else ("CellAge", "CellAge signatures")
            members = {g["symbol"].upper() for g in self.aging_genes(species) if any(s.split(" (via")[0] in wanted for s in g["sources"])}
            sets[collection] = ("GenAge ageing genes" if collection == "genage" else "CellAge senescence genes", members)
        else:
            raise ValueError(f"Unknown gene-set collection '{collection}'.")
        return sets
