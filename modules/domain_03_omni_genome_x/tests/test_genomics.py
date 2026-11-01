"""OMNI-GENOME-X: reference parsing, queries, enrichment maths and the API, on tiny synthetic files."""
from pathlib import Path

import pytest
from scipy.stats import hypergeom

from modules.domain_03_omni_genome_x.enrichment import benjamini_hochberg, enrich
from modules.domain_03_omni_genome_x.fixtures import DATASET_NAMES, write_reference
from modules.domain_03_omni_genome_x.index import ReferenceIndex
from modules.domain_03_omni_genome_x.reference import build_index
from tests.support import assert_result_schemas, auth

def test_index_parses_sources_and_answers_queries(tmp_path):
    paths = write_reference(tmp_path)
    meta = build_index(paths, tmp_path / "index.sqlite", log=lambda _m: None)
    assert meta["counts"]["gencode_mouse"] == 10 and meta["counts"]["go_terms"] == 2  # obsolete term dropped
    assert "go_human" in meta["skipped"]
    index = ReferenceIndex(tmp_path / "index.sqlite")
    assert [g["symbol"] for g in index.search("gene1")][0] == "Gene1"
    detail = index.gene_detail("gene1")
    assert detail["chrom"] == "1" and detail["gene_id"] == "ENSMUSG00000000001"
    assert detail["orthologs"] == [{"species": "human", "symbol": "GENE1", "entrez": "21", "xref": "HGNC:1"}]
    assert detail["go"]["biological_process"][0]["name"] == "planted age process"
    assert detail["pathways"] == [{"id": "R-MMU-1", "name": "Planted pathway"}]
    assert detail["aging"][0]["via"] == "human ortholog GENE1"  # GenAge human entry reaches the mouse gene
    gene7 = [t["name"] for t in index.gene_detail("Gene7")["go"].get("biological_process", [])]
    assert gene7 == ["planted age process"]  # the NOT-qualified "unrelated process" annotation is excluded
    chromosomes = {c["chrom"]: c for c in index.chromosomes("mouse", bin_mb=2)}
    assert list(chromosomes) == ["1", "2", "X"] and chromosomes["1"]["protein_coding"] == 6
    assert sum(chromosomes["2"]["density"]) == 1  # the lncRNA is not counted in protein-coding density
    aging = {g["symbol"]: g["sources"] for g in index.aging_genes("mouse")}
    assert aging["Gene8"] == ["GenAge model organisms"] and "GenAge human (via human ortholog)" in aging["Gene1"]


def test_index_answers_concurrent_queries_from_many_threads(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    build_index(write_reference(tmp_path), tmp_path / "index.sqlite", log=lambda _m: None)
    index = ReferenceIndex(tmp_path / "index.sqlite")
    expected = {f"Gene{i}": index.gene_detail(f"Gene{i}") for i in range(10)}

    def work(n: int) -> bool:
        symbol = f"Gene{n % 10}"
        return index.gene_detail(symbol) == expected[symbol] and len(index.chromosomes("mouse")) == 3

    with ThreadPoolExecutor(max_workers=12) as pool:  # the API's thread pool, in miniature
        assert all(pool.map(work, range(600)))
    index.close()


def test_enrichment_matches_the_hypergeometric_and_bh():
    universe = [f"G{i}" for i in range(100)]
    sets = {"S1": ("hit-rich", {f"G{i}" for i in range(10)}), "S2": ("unrelated", {f"G{i}" for i in range(50, 70)})}
    out = enrich(["G0", "G1", "G2", "G3", "G60"], universe, sets, collection="test", min_size=5)
    top = out["results"][0]
    assert top["id"] == "S1" and top["overlap"] == 4
    N, K, n = 30, 10, 5  # universe restricted to annotated genes
    assert top["p_value"] == pytest.approx(hypergeom.sf(3, N, K, n))
    assert benjamini_hochberg([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.04, 0.04])
    single = enrich(["G0", "G1"], universe, {"curated": ("list", {"G0", "G5"})}, collection="genage", min_size=1, restrict_universe=False)
    assert single["universe_annotated"] == 100  # every measured gene could have been on the list
    assert single["results"][0]["p_value"] == pytest.approx(hypergeom.sf(0, 100, 2, 2))


def _register(client, name: str, path: Path, uses=("research",)) -> str:
    d = client.post("/api/v1/datasets", json={"name": name, "source": "synthetic", "license": "CC0", "permitted_uses": list(uses)}, headers=auth("alice"))
    assert d.status_code == 201, d.text
    v = client.post(f"/api/v1/datasets/{d.json()['id']}/versions", json={"version": "1", "path": str(path)}, headers=auth("alice"))
    assert v.status_code == 201, v.text
    return v.json()["id"]


def _run(client, workflow_id: str, inputs=None, parameters=None) -> dict:
    r = client.post("/api/v1/workflows/runs", json={"workflow_id": workflow_id, "inputs": inputs or {}, "parameters": parameters or {}}, headers=auth("alice"))
    assert r.status_code == 202, r.text
    run = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth("alice")).json()
    assert run["state"] == "succeeded", run.get("error")
    assert_result_schemas(client, run["id"])
    return run


def test_genomics_api_end_to_end_recovers_the_planted_signal(client, roots, h5ad_path):
    assert client.get("/api/v1/genomics/status", headers=auth("alice")).json()["available"] is False
    blocked = client.get("/api/v1/genomics/genes?q=Gene1", headers=auth("alice"))
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "readiness_blocked"  # not built yet

    names = DATASET_NAMES
    for key, path in write_reference(roots["data"]).items():
        _register(client, names[key], path)
    build = _run(client, "genomics.build_reference_index")
    assert build["outputs"]["final"]["counts"]["gencode_mouse"] == 10

    status = client.get("/api/v1/genomics/status", headers=auth("alice")).json()
    assert status["available"] and status["sources"]["gencode_mouse"]["sha256"]
    gene = client.get("/api/v1/genomics/genes/Gene1", headers=auth("alice")).json()
    assert gene["orthologs"][0]["symbol"] == "GENE1" and gene["pathways"][0]["name"] == "Planted pathway"
    assert client.get("/api/v1/genomics/genes/NoSuchGene", headers=auth("alice")).status_code == 404
    assert [c["chrom"] for c in client.get("/api/v1/genomics/chromosomes", headers=auth("alice")).json()["items"]] == ["1", "2", "X"]

    liver = _register(client, "synthetic_liver", h5ad_path)
    _run(client, "aging.gene_stability_audit", {"dataset_version_id": liver}, {"max_features": 6})
    enrichment = _run(client, "genomics.enrichment")
    assert enrichment["outputs"]["final"]["collections"][0]["significant"] >= 1

    agex = client.get("/api/v1/genomics/agex-genes", headers=auth("alice")).json()
    assert agex["available"] and {g["symbol"] for g in agex["genes"]} == {f"Gene{i}" for i in range(6)}
    assert all(g["locus"]["chrom"] == "1" for g in agex["genes"])
    one = client.get("/api/v1/genomics/agex-genes/gene0", headers=auth("alice")).json()
    assert one["symbol"] == "Gene0" and one["selected_folds"] == agex["n_folds"]
    assert client.get("/api/v1/genomics/agex-genes/NoSuchGene", headers=auth("alice")).json()["selected_folds"] == 0
    detailed = client.get("/api/v1/genomics/agex-genes?details=true", headers=auth("alice")).json()
    assert next(g for g in detailed["genes"] if g["symbol"] == "Gene1")["orthologs"][0]["symbol"] == "GENE1"
    go = next(c for c in agex["enrichment"]["collections"] if c["collection"] == "go_bp")
    assert go["results"][0]["name"] == "planted age process" and go["results"][0]["q_value"] < 0.05

    adhoc = client.post("/api/v1/genomics/enrichment", json={"genes": ["Gene0", "Gene1", "Gene2"], "collections": ["reactome"], "min_set_size": 1}, headers=auth("alice")).json()
    assert adhoc["collections"][0]["results"][0]["genes"] == ["GENE0", "GENE1", "GENE2"]
