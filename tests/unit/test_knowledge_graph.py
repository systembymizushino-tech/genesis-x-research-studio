"""Domain K: the reference graph (Hetionet format plus ontologies) and the Discovery Lineage Graph."""
import gzip
from pathlib import Path

from genesis_x_evidence.reference_graph import ReferenceGraph, build_graph
from tests.conftest import auth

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


def test_build_and_query(tmp_path):
    meta = build_graph(write_sources(tmp_path / "src"), tmp_path / "graph.sqlite", log=lambda _m: None)
    assert meta["counts"]["hetionet_nodes"] == 7 and meta["counts"]["hetionet_edges"] == 7
    assert meta["counts"]["cell_ontology_terms"] == 2  # the obsolete term is dropped
    g = ReferenceGraph(tmp_path / "graph.sqlite")
    assert g.search("cdkn2a")[0]["id"] == "Gene::1029"
    assert g.search("hepatocyte")[0]["id"] == "Cell Type::CL:0000182"
    assert [n["node"]["id"] for n in g.neighbors("Cell Type::CL:0000182", ["is_a"])] == ["Cell Type::CL:0000000"]
    assert g.degree("Gene::1029") == {"GiG": 1, "GpBP": 1, "AeG": 1}
    # CDKN2A reaches breast cancer through TP53; the shared GO process is a bulk edge and is skipped by default.
    paths = g.paths("Gene::1029", "Disease::DOID:1612")
    assert [[s["to"]["name"] for s in p] for p in paths] == [["TP53", "breast cancer"]]
    via_bulk = g.paths("Gene::1029", "Gene::5321", include_bulk=True)
    assert via_bulk and via_bulk[0][0]["metaedge"] == "GpBP"
    assert g.paths("Gene::1029", "Gene::5321", max_length=2) == []  # only connected through the bulk GO edge within two steps
    sub = g.neighbourhood(["Gene::7157"])
    names = {n["name"] for n in sub["nodes"]}
    assert {"CDKN2A", "breast cancer", "Aspirin"} <= names  # its partner, its disease, and a drug that treats that disease
    g.close()


def test_reference_graph_and_lineage_through_the_api(client, roots, h5ad_path):
    def register(name, path):
        d = client.post("/api/v1/datasets", json={"name": name, "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice")).json()
        return client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(path)}, headers=auth("alice")).json()["id"]

    assert client.get("/api/v1/knowledge-graph/reference/status", headers=auth("alice")).json()["available"] is False
    blocked = client.post("/api/v1/workflows/runs", json={"workflow_id": "knowledge.build_reference_graph", "inputs": {}, "parameters": {}}, headers=auth("alice"))
    assert client.get(f"/api/v1/workflows/runs/{blocked.json()['id']}", headers=auth("alice")).json()["state"] == "failed"  # Hetionet not registered

    sources = write_sources(roots["data"] / "kg")
    register("hetionet_nodes", sources["hetionet_nodes"])
    register("hetionet", sources["hetionet_edges"])
    register("cell_ontology", sources["cell_ontology"])
    run = client.post("/api/v1/workflows/runs", json={"workflow_id": "knowledge.build_reference_graph", "inputs": {}, "parameters": {}}, headers=auth("alice")).json()
    assert client.get(f"/api/v1/workflows/runs/{run['id']}", headers=auth("alice")).json()["state"] == "succeeded"

    status = client.get("/api/v1/knowledge-graph/reference/status", headers=auth("alice")).json()
    assert status["available"] and status["counts"]["hetionet_edges"] == 7 and "uberon" in status["skipped"]
    assert client.get("/api/v1/knowledge-graph/reference/search?q=aspirin", headers=auth("alice")).json()["items"][0]["kind"] == "Compound"
    node = client.get("/api/v1/knowledge-graph/reference/nodes/Gene::5321", headers=auth("alice")).json()
    assert {n["node"]["name"] for n in node["neighbors"]} >= {"Aspirin"}
    paths = client.get("/api/v1/knowledge-graph/reference/paths?source=Gene::1029&target=Disease::DOID:1612", headers=auth("alice")).json()
    assert len(paths["paths"]) == 1
    assert client.get("/api/v1/knowledge-graph/reference/nodes/Gene::0", headers=auth("alice")).status_code == 404

    # Lineage: dataset -> version -> run -> result, and a claim citing the version.
    liver = register("synthetic_liver", h5ad_path)
    audit = client.post("/api/v1/workflows/runs", json={"workflow_id": "aging.gene_stability_audit", "inputs": {"dataset_version_id": liver}, "parameters": {"max_features": 6}},
                        headers=auth("alice")).json()
    claim = client.post("/api/v1/evidence/claims", json={"statement": "Gene0 differs between age stages in this cohort.", "claim_type": "observation"}, headers=auth("alice")).json()
    source = client.post("/api/v1/evidence/sources", json={"source_type": "dataset", "citation": "synthetic liver", "independence_group": "synthetic", "dataset_version_id": liver},
                         headers=auth("alice")).json()
    client.post(f"/api/v1/evidence/claims/{claim['id']}/links", json={"source_id": source["id"], "relation": "supports"}, headers=auth("alice"))
    graph = client.get("/api/v1/knowledge-graph/lineage", headers=auth("alice")).json()
    relations = {(e["source"], e["relation"]) for e in graph["edges"]}
    assert (liver, "input_to") in relations and (audit["id"], "produced") in relations and (source["id"], "supports") in relations
    traced = client.get(f"/api/v1/knowledge-graph/lineage/{claim['id']}?direction=up", headers=auth("alice")).json()
    assert liver in {n["id"] for n in traced["upstream"]}
    downstream = client.get(f"/api/v1/knowledge-graph/lineage/{liver}?direction=down", headers=auth("alice")).json()
    kinds = {n["kind"] for n in downstream["downstream"]}
    assert {"run", "result", "evidence_source", "claim"} <= kinds
