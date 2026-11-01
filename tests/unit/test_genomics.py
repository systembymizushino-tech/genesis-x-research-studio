"""OMNI-GENOME-X: reference parsing, queries, enrichment maths and the API, on tiny synthetic files."""
import gzip
import zipfile
from pathlib import Path

import pytest
from scipy.stats import hypergeom

from modules.genomics.omni_genome_x.enrichment import benjamini_hochberg, enrich
from modules.genomics.omni_genome_x.index import ReferenceIndex
from modules.genomics.omni_genome_x.reference import build_index
from tests.conftest import auth

# Gene0-Gene9 on the mouse genome; the synthetic liver plants an age signal in Gene0-Gene5.
MOUSE_GENES = [("1", 1_000_000 + i * 3_000_000, f"Gene{i}", "protein_coding") for i in range(6)] + [
    ("2", 2_000_000, "Gene6", "protein_coding"), ("2", 9_000_000, "Gene7", "lncRNA"), ("X", 5_000_000, "Gene8", "protein_coding"), ("X", 7_000_000, "Gene9", "protein_coding"),
]


def write_reference(root: Path) -> dict[str, Path]:
    ref = root / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    gtf = ref / "mouse.gtf.gz"
    with gzip.open(gtf, "wt") as f:
        f.write("##description: synthetic\n")
        for i, (chrom, start, name, biotype) in enumerate(MOUSE_GENES):
            attrs = f'gene_id "ENSMUSG{i:011d}.1"; gene_type "{biotype}"; gene_name "{name}"; mgi_id "MGI:{i}";'
            f.write(f"chr{chrom}\tHAVANA\tgene\t{start}\t{start + 5000}\t.\t+\t.\t{attrs}\n")
            f.write(f"chr{chrom}\tHAVANA\ttranscript\t{start}\t{start + 5000}\t.\t+\t.\t{attrs}\n")
    human = ref / "human.gtf.gz"
    with gzip.open(human, "wt") as f:
        f.write(f'chr7\tHAVANA\tgene\t100\t900\t.\t-\t.\tgene_id "ENSG00000000001.3"; gene_type "protein_coding"; gene_name "GENE1"; hgnc_id "HGNC:1";\n')
    mgi = ref / "orthologs.rpt"
    mgi.write_text(
        "DB Class Key\tCommon Organism Name\tNCBI Taxon ID\tSymbol\tEntrezGene ID\tMouse MGI ID\tHGNC ID\n"
        "100\tmouse, laboratory\t10090\tGene1\t11\tMGI:1\t\n100\thuman\t9606\tGENE1\t21\t\tHGNC:1\n"
    )
    obo = ref / "go.obo"
    obo.write_text(
        "format-version: 1.2\n\n[Term]\nid: GO:0000001\nname: planted age process\nnamespace: biological_process\n\n"
        "[Term]\nid: GO:0000002\nname: unrelated process\nnamespace: biological_process\n\n"
        "[Term]\nid: GO:0000003\nname: retired process\nnamespace: biological_process\nis_obsolete: true\n\n[Typedef]\nid: part_of\n"
    )
    gaf = ref / "mouse.gaf.gz"
    with gzip.open(gaf, "wt") as f:
        f.write("!gaf-version: 2.2\n")
        for g in range(10):  # planted term: the six signal genes plus four others
            f.write(f"MGI\tMGI:{g}\tGene{g}\tinvolved_in\tGO:0000001\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
        for g in range(10, 40):
            f.write(f"MGI\tMGI:{g}\tGene{g}\tinvolved_in\tGO:0000002\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
        f.write("MGI\tMGI:7\tGene7\tNOT|involved_in\tGO:0000002\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
    pathways = ref / "pathways.txt"
    pathways.write_text("R-MMU-1\tPlanted pathway\tMus musculus\nR-BTA-9\tCow pathway\tBos taurus\n")
    hierarchy = ref / "hierarchy.txt"
    hierarchy.write_text("R-MMU-0\tR-MMU-1\n")
    ens = ref / "ensembl2reactome.txt"
    ens.write_text("".join(f"ENSMUSG{i:011d}\tR-MMU-1\turl\tPlanted pathway\tIEA\tMus musculus\n" for i in range(3)) + "ENSG00000000001\tR-HSA-1\turl\tX\tTAS\tHomo sapiens\n")
    genage = ref / "genage_human.zip"
    with zipfile.ZipFile(genage, "w") as z:
        z.writestr("genage_human.csv", "GenAge ID,symbol,name,entrez gene id,uniprot,why\n1,GENE1,gene one,21,X,mammal\n")
    models = ref / "genage_models.zip"
    with zipfile.ZipFile(models, "w") as z:
        z.writestr("genage_models.csv", "GenAge ID,symbol,name,organism,entrez gene id,avg lifespan change (max obsv),lifespan effect,longevity influence\n"
                   "1,Gene8,eight,Mus musculus,8,10,Increase,Pro-Longevity\n2,daf-2,worm,Caenorhabditis elegans,9,,Increase,Anti-Longevity\n")
    return {"gencode_mouse": gtf, "gencode_human": human, "orthologs": mgi, "go_terms": obo, "go_mouse": gaf, "reactome_pathways": pathways,
            "reactome_hierarchy": hierarchy, "reactome_genes": ens, "genage_human": genage, "genage_models": models}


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
    return run


def test_genomics_api_end_to_end_recovers_the_planted_signal(client, roots, h5ad_path):
    assert client.get("/api/v1/genomics/status", headers=auth("alice")).json()["available"] is False
    blocked = client.get("/api/v1/genomics/genes?q=Gene1", headers=auth("alice"))
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "readiness_blocked"  # not built yet

    names = {"gencode_mouse": "gencode_mouse_m39", "gencode_human": "gencode_human_v50", "orthologs": "mgi_mouse_human_orthologs", "go_terms": "go_basic",
             "go_mouse": "go_annotations_mouse", "reactome_pathways": "reactome_pathways", "reactome_hierarchy": "reactome_hierarchy",
             "reactome_genes": "reactome_ensembl", "genage_human": "genage_human", "genage_models": "genage_models"}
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
