"""Reference knowledge graph: Hetionet plus the Cell Ontology, UBERON and GO hierarchies.

Built once into a read-only SQLite file from registered dataset versions, like the genome
reference index. Node identifiers follow Hetionet (``Kind::identifier``, e.g. ``Gene::1029``,
``Compound::DB00945``, ``Anatomy::UBERON:0002107``); ontology terms use the same kinds, so the
hierarchies attach to the Hetionet nodes that share their identifiers. This graph holds reference
knowledge only; claims made on the platform live in the evidence store and its claim-backed edges.
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import threading
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any

# Hetionet v1.0 metaedges: abbreviation -> (source kind, verb, target kind)
METAEDGES: dict[str, tuple[str, str, str]] = {
    "AdG": ("Anatomy", "downregulates", "Gene"), "AeG": ("Anatomy", "expresses", "Gene"), "AuG": ("Anatomy", "upregulates", "Gene"),
    "CbG": ("Compound", "binds", "Gene"), "CcSE": ("Compound", "causes", "Side Effect"), "CdG": ("Compound", "downregulates", "Gene"),
    "CpD": ("Compound", "palliates", "Disease"), "CrC": ("Compound", "resembles", "Compound"), "CtD": ("Compound", "treats", "Disease"),
    "CuG": ("Compound", "upregulates", "Gene"), "DaG": ("Disease", "associates", "Gene"), "DdG": ("Disease", "downregulates", "Gene"),
    "DlA": ("Disease", "localizes", "Anatomy"), "DpS": ("Disease", "presents", "Symptom"), "DrD": ("Disease", "resembles", "Disease"),
    "DuG": ("Disease", "upregulates", "Gene"), "GcG": ("Gene", "covaries", "Gene"), "GiG": ("Gene", "interacts", "Gene"),
    "GpBP": ("Gene", "participates", "Biological Process"), "GpCC": ("Gene", "participates", "Cellular Component"),
    "GpMF": ("Gene", "participates", "Molecular Function"), "GpPW": ("Gene", "participates", "Pathway"), "Gr>G": ("Gene", "regulates", "Gene"),
    "PCiC": ("Pharmacologic Class", "includes", "Compound"),
    # ontology hierarchies added here
    "is_a": ("*", "is a", "*"), "part_of": ("*", "part of", "*"),
}

# Expression and GO-membership edges dominate the graph (1.4 million of 2.25 million); paths through
# them say little about mechanism, so path search skips them unless asked.
BULK_METAEDGES = {"AeG", "AdG", "AuG", "GpBP", "GpCC", "GpMF", "is_a", "part_of"}

GO_KIND = {"biological_process": "Biological Process", "cellular_component": "Cellular Component", "molecular_function": "Molecular Function"}

SCHEMA = """
CREATE TABLE nodes (id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, name_upper TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE edges (source TEXT NOT NULL, metaedge TEXT NOT NULL, target TEXT NOT NULL);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
INDEXES = """
CREATE INDEX ix_nodes_kind ON nodes(kind);
CREATE INDEX ix_nodes_name ON nodes(name_upper);
CREATE INDEX ix_edges_source ON edges(source, metaedge);
CREATE INDEX ix_edges_target ON edges(target, metaedge);
"""


# ------------------------------------------------------------------ parsers


def parse_hetionet_nodes(path: Path) -> Iterator[tuple[str, str, str]]:
    with path.open(encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        if header[:3] != ["id", "name", "kind"]:
            raise ValueError(f"Unexpected Hetionet node header: {header}")
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[0]:
                yield parts[0], parts[2], parts[1]


def parse_hetionet_edges(path: Path) -> Iterator[tuple[str, str, str]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        if header[:3] != ["source", "metaedge", "target"]:
            raise ValueError(f"Unexpected Hetionet edge header: {header}")
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 3:
                yield parts[0], parts[1], parts[2]


def parse_obo(path: Path, prefix: str, kind: str | Callable[[str], str | None]) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    """Terms (id, kind, name) and is_a / part_of edges for ``prefix:`` terms of an OBO file, without obsolete ones."""
    nodes: list[tuple[str, str, str]] = []
    edges: list[tuple[str, str, str]] = []
    term: dict[str, Any] | None = None

    def flush() -> None:
        if not term or term.get("obsolete") or not term.get("id", "").startswith(prefix + ":"):
            return
        k = kind(term.get("namespace", "")) if callable(kind) else kind
        if not k:
            return
        node = f"{k}::{term['id']}"
        nodes.append((node, k, term.get("name", term["id"])))
        for parent in term.get("is_a", []):
            if parent.startswith(prefix + ":"):
                edges.append((node, "is_a", f"{k}::{parent}"))
        for parent in term.get("part_of", []):
            if parent.startswith(prefix + ":"):
                edges.append((node, "part_of", f"{k}::{parent}"))

    with path.open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith("["):
                flush()
                term = {"is_a": [], "part_of": []} if line == "[Term]" else None
                continue
            if term is None or ": " not in line:
                continue
            key, value = line.split(": ", 1)
            value = value.split(" ! ")[0].strip()
            if key in ("id", "name", "namespace"):
                term[key] = value
            elif key == "is_obsolete" and value == "true":
                term["obsolete"] = True
            elif key == "is_a":
                term["is_a"].append(value.split()[0])
            elif key == "relationship" and value.startswith("part_of "):
                term["part_of"].append(value.split()[1])
    flush()
    return nodes, edges


SOURCES: dict[str, tuple[str, str]] = {
    # key -> (registered dataset name, what it contributes)
    "hetionet_nodes": ("hetionet_nodes", "Hetionet v1.0 nodes"),
    "hetionet_edges": ("hetionet", "Hetionet v1.0 edges"),
    "cell_ontology": ("cell_ontology", "Cell Ontology"),
    "uberon": ("uberon", "UBERON anatomy"),
    "go_terms": ("go_basic", "Gene Ontology"),
}
REQUIRED = ("hetionet_nodes", "hetionet_edges")


def build_graph(paths: dict[str, Path], out: Path, *, provenance: dict[str, Any] | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    from genesis_x_core.provenance import utcnow

    missing = [k for k in REQUIRED if k not in paths]
    if missing:
        raise ValueError(f"Required sources missing: {missing}")
    tmp = out.with_suffix(".part")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    counts: dict[str, int] = {}

    def add_nodes(rows: Iterable[tuple[str, str, str]], source: str) -> int:
        n = 0
        batch = []
        for node_id, kind, name in rows:
            batch.append((node_id, kind, name, name.upper(), source))
            if len(batch) >= 50_000:
                con.executemany("INSERT OR IGNORE INTO nodes VALUES (?,?,?,?,?)", batch)
                n += len(batch)
                batch = []
        con.executemany("INSERT OR IGNORE INTO nodes VALUES (?,?,?,?,?)", batch)
        return n + len(batch)

    def add_edges(rows: Iterable[tuple[str, str, str]]) -> int:
        n = 0
        batch = []
        for row in rows:
            batch.append(row)
            if len(batch) >= 100_000:
                con.executemany("INSERT INTO edges VALUES (?,?,?)", batch)
                n += len(batch)
                batch = []
        con.executemany("INSERT INTO edges VALUES (?,?,?)", batch)
        return n + len(batch)

    counts["hetionet_nodes"] = add_nodes(parse_hetionet_nodes(paths["hetionet_nodes"]), "hetionet")
    log(f"hetionet nodes: {counts['hetionet_nodes']}")
    counts["hetionet_edges"] = add_edges(parse_hetionet_edges(paths["hetionet_edges"]))
    log(f"hetionet edges: {counts['hetionet_edges']}")
    ontologies = {"cell_ontology": ("CL", "Cell Type"), "uberon": ("UBERON", "Anatomy"), "go_terms": ("GO", lambda ns: GO_KIND.get(ns))}
    for key, (prefix, kind) in ontologies.items():
        if key not in paths:
            continue
        nodes, edges = parse_obo(paths[key], prefix, kind)
        added = add_nodes(nodes, key)
        counts[f"{key}_terms"] = added
        counts[f"{key}_relations"] = add_edges(edges)
        log(f"{key}: {added} terms, {counts[f'{key}_relations']} relations")
    con.executescript(INDEXES)
    meta = {"built_at": utcnow().isoformat(), "counts": counts, "skipped": sorted(k for k in SOURCES if k not in paths), "provenance": provenance or {}}
    con.executemany("INSERT INTO meta VALUES (?, ?)", [(k, json.dumps(v)) for k, v in meta.items()])
    con.commit()
    con.close()
    tmp.replace(out)
    return meta


# ------------------------------------------------------------------ queries


class ReferenceGraph:
    """Read-only queries; one SQLite connection per thread (the API serves from a thread pool)."""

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

    def meta(self) -> dict[str, Any]:
        return {r["key"]: json.loads(r["value"]) for r in self.con.execute("SELECT key, value FROM meta")}

    def kinds(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.con.execute("SELECT kind, COUNT(*) AS nodes FROM nodes GROUP BY kind ORDER BY nodes DESC")]

    def node(self, node_id: str) -> dict[str, Any] | None:
        row = self.con.execute("SELECT id, kind, name, source FROM nodes WHERE id = ?", (node_id,)).fetchone()
        return dict(row) if row else None

    def search(self, query: str, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        q = query.strip().upper()
        if not q:
            return []
        args: list[Any] = [q, q + "%", "%" + q + "%"]
        where = "WHERE (id = ? OR name_upper LIKE ? OR name_upper LIKE ?)"
        if kind:
            where += " AND kind = ?"
            args.append(kind)
        rows = self.con.execute(
            f"SELECT id, kind, name, source FROM nodes {where} ORDER BY name_upper = ? DESC, name_upper LIKE ? DESC, length(name) LIMIT ?",
            (*args, q, q + "%", limit),
        )
        return [dict(r) for r in rows]

    def degree(self, node_id: str) -> dict[str, int]:
        out: dict[str, int] = defaultdict(int)
        for r in self.con.execute("SELECT metaedge, COUNT(*) AS n FROM edges WHERE source = ? GROUP BY metaedge", (node_id,)):
            out[r["metaedge"]] += r["n"]
        for r in self.con.execute("SELECT metaedge, COUNT(*) AS n FROM edges WHERE target = ? GROUP BY metaedge", (node_id,)):
            out[r["metaedge"]] += r["n"]
        return dict(out)

    def neighbors(self, node_id: str, metaedges: Iterable[str] | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Neighbours, filtered by metaedge in SQL; without a filter, the rarer relationship types come first."""
        wanted = sorted(set(metaedges)) if metaedges else None
        out = []
        for direction, mine, other in (("out", "source", "target"), ("in", "target", "source")):
            if wanted:
                marks = ",".join("?" * len(wanted))
                rows = self.con.execute(
                    f"SELECT e.metaedge, n.id, n.kind, n.name FROM edges e JOIN nodes n ON n.id = e.{other} WHERE e.{mine} = ? AND e.metaedge IN ({marks}) ORDER BY n.name LIMIT ?",
                    (node_id, *wanted, limit),
                )
            else:
                bulk = ",".join(f"'{m}'" for m in sorted(BULK_METAEDGES) if "'" not in m)
                rows = self.con.execute(
                    f"SELECT e.metaedge, n.id, n.kind, n.name FROM edges e JOIN nodes n ON n.id = e.{other} WHERE e.{mine} = ? "
                    f"ORDER BY e.metaedge IN ({bulk}), e.metaedge, n.name LIMIT ?",
                    (node_id, limit),
                )
            for r in rows:
                out.append({"metaedge": r["metaedge"], "verb": METAEDGES.get(r["metaedge"], ("", r["metaedge"], ""))[1], "direction": direction,
                            "node": {"id": r["id"], "kind": r["kind"], "name": r["name"]}})
        return out[:limit] if not wanted else out

    def _adjacent(self, node_id: str, skip: set[str]) -> list[tuple[str, str, str]]:
        rows = [(r["metaedge"], r["target"], "out") for r in self.con.execute("SELECT metaedge, target FROM edges WHERE source = ?", (node_id,))]
        rows += [(r["metaedge"], r["source"], "in") for r in self.con.execute("SELECT metaedge, source FROM edges WHERE target = ?", (node_id,))]
        return [r for r in rows if r[0] not in skip]

    def paths(self, start: str, goal: str, *, max_length: int = 3, include_bulk: bool = False, limit: int = 20, max_frontier: int = 20_000) -> list[list[dict[str, Any]]]:
        """Shortest connecting paths (up to ``max_length`` edges), breadth first from both ends."""
        skip = set() if include_bulk else BULK_METAEDGES
        if start == goal:
            return []
        parents: dict[str, list[tuple[str, str, str]]] = {start: []}
        frontier = deque([start])
        depth = 0
        found: list[str] = []
        while frontier and depth < max_length and not found:
            depth += 1
            nxt: deque[str] = deque()
            for node in frontier:
                for metaedge, other, direction in self._adjacent(node, skip):
                    if other not in parents:
                        parents[other] = [(node, metaedge, direction)]
                        nxt.append(other)
                        if other == goal:
                            found.append(other)
                    elif other == goal and parents[other] and depth == len(self._trace(parents, node)) + 1:
                        parents[other].append((node, metaedge, direction))
                if len(nxt) > max_frontier:
                    break
            frontier = nxt
        if goal not in parents:
            return []
        out = []
        for chain in self._chains(parents, goal, limit):
            steps = []
            for a, metaedge, direction, b in chain:
                steps.append({"from": self.node(a), "metaedge": metaedge, "verb": METAEDGES.get(metaedge, ("", metaedge, ""))[1], "direction": direction, "to": self.node(b)})
            out.append(steps)
        return out

    def _trace(self, parents: dict[str, list[tuple[str, str, str]]], node: str) -> list[str]:
        chain = []
        while parents.get(node):
            node = parents[node][0][0]
            chain.append(node)
        return chain

    def _chains(self, parents: dict[str, list[tuple[str, str, str]]], node: str, limit: int) -> list[list[tuple[str, str, str, str]]]:
        if not parents.get(node):
            return [[]]
        out = []
        for parent, metaedge, direction in parents[node]:
            for chain in self._chains(parents, parent, limit):
                out.append([*chain, (parent, metaedge, direction, node)])
                if len(out) >= limit:
                    return out
        return out

    def genes_by_entrez(self, entrez_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        out = {}
        for e in entrez_ids:
            n = self.node(f"Gene::{e}")
            if n:
                out[e] = n
        return out

    def neighbourhood(self, seeds: list[str], *, per_kind: dict[str, int] | None = None) -> dict[str, Any]:
        """A readable subgraph around seed genes: their drugs, diseases, pathways and interaction partners."""
        caps = per_kind or {"CbG": 6, "DaG": 6, "GpPW": 5, "GiG": 5, "CtD": 3}
        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, str]] = []
        for seed in seeds:
            node = self.node(seed)
            if node is None:
                continue
            nodes[seed] = node | {"seed": True}
            for metaedge, cap in caps.items():
                if metaedge == "CtD":
                    continue
                for nb in self.neighbors(seed, [metaedge], limit=cap):
                    other = nb["node"]
                    nodes.setdefault(other["id"], other | {"seed": False})
                    a, b = (seed, other["id"]) if nb["direction"] == "out" else (other["id"], seed)
                    edges.append({"source": a, "target": b, "metaedge": metaedge})
        # Drugs that treat the diseases linked to the seeds.
        if caps.get("CtD"):
            for disease in [n for n in list(nodes.values()) if n["kind"] == "Disease"]:
                for nb in self.neighbors(disease["id"], ["CtD"], limit=caps["CtD"]):
                    other = nb["node"]
                    nodes.setdefault(other["id"], other | {"seed": False})
                    edges.append({"source": other["id"], "target": disease["id"], "metaedge": "CtD"})
        unique = {(e["source"], e["target"], e["metaedge"]): e for e in edges}
        return {"nodes": list(nodes.values()), "edges": list(unique.values())}
