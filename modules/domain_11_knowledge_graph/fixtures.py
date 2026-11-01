"""Miniature, clearly synthetic sources in the real formats (Hetionet nodes TSV and edges SIF, an OBO ontology) for tests and the example."""
from __future__ import annotations

import gzip
from pathlib import Path

NODES = [
    ("Gene::1029", "CDKN2A", "Gene"), ("Gene::7157", "TP53", "Gene"), ("Gene::5321", "PLA2G4A", "Gene"),
    ("Compound::DB00945", "Aspirin", "Compound"), ("Disease::DOID:1612", "breast cancer", "Disease"),
    ("Biological Process::GO:0000001", "planted process", "Biological Process"), ("Anatomy::UBERON:0002107", "liver", "Anatomy"),
]
EDGES = [
    ("Gene::1029", "GiG", "Gene::7157"), ("Disease::DOID:1612", "DaG", "Gene::7157"), ("Compound::DB00945", "CbG", "Gene::5321"),
    ("Compound::DB00945", "CtD", "Disease::DOID:1612"), ("Gene::1029", "GpBP", "Biological Process::GO:0000001"),
    ("Gene::5321", "GpBP", "Biological Process::GO:0000001"), ("Anatomy::UBERON:0002107", "AeG", "Gene::1029"),
]
CL = """format-version: 1.2

[Term]
id: CL:0000000
name: cell

[Term]
id: CL:0000182
name: hepatocyte
is_a: CL:0000000 ! cell

[Term]
id: CL:0000999
name: retired cell
is_obsolete: true
"""


def write_sources(root: Path) -> dict[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    nodes = root / "hetionet-nodes.tsv"
    nodes.write_text("id\tname\tkind\n" + "".join(f"{i}\t{n}\t{k}\n" for i, n, k in NODES))
    edges = root / "hetionet-edges.sif.gz"
    with gzip.open(edges, "wt") as f:
        f.write("source\tmetaedge\ttarget\n" + "".join(f"{a}\t{m}\t{b}\n" for a, m, b in EDGES))
    cl = root / "cl.obo"
    cl.write_text(CL)
    return {"hetionet_nodes": nodes, "hetionet_edges": edges, "cell_ontology": cl}


# Registered dataset names the graph build looks for (datasets/manifest.yaml ids), keyed like write_sources' output.
DATASET_NAMES = {"hetionet_nodes": "hetionet_nodes", "hetionet_edges": "hetionet", "cell_ontology": "cell_ontology"}
