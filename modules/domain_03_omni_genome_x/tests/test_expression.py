"""Domain 03: donor-level differential expression, interaction networks and human genetic evidence."""
import gzip
import zipfile

import numpy as np
import pytest
from scipy import stats

from modules.domain_03_omni_genome_x.de import pseudobulk_de
from modules.domain_03_omni_genome_x.fixtures import DATASET_NAMES, write_network_sources, write_reference
from modules.domain_03_omni_genome_x.gwas import bh, gwas_genes, overlap
from modules.domain_03_omni_genome_x.network import components, interaction_enrichment, load_links, protein_symbols
from tests.support import auth, register_synthetic, run_workflow

STAGES = ["y"] * 4 + ["m"] * 3 + ["o"] * 2


def _counts(effect: np.ndarray, rng) -> np.ndarray:
    G = len(effect)
    base = rng.gamma(2, 50, G)
    disp = rng.gamma(2, 0.05, G)
    rows = []
    for s in STAGES:
        mu = base / base.sum() * 3e7 * np.exp(effect * (s == "o"))
        rows.append(rng.poisson(rng.gamma(1 / disp, mu * disp)))
    return np.asarray(rows, dtype=float)


def test_de_recovers_planted_genes_with_measured_calibration():
    """Over six negative-binomial simulations (4 young vs 2 old donors, 100 of 3,000 genes changed):
    power on planted genes, the average false discovery proportion and the null p-value rate.

    The moderated test is mildly liberal at this sample size (about 5.5% of null p-values below 0.05 and
    an average false discovery proportion near 7% at a nominal 5%); the bounds below hold it to that and
    the module's limitations state it.
    """
    fdp, power, null05 = [], [], []
    for seed in range(6):
        rng = np.random.default_rng(seed)
        effect = np.zeros(3000)
        effect[:100] = rng.choice([-1.5, 1.5], 100)
        res = pseudobulk_de(_counts(effect, rng), [f"g{i}" for i in range(3000)], STAGES, baseline="y", contrast="o")
        rows = {r["gene"]: r for r in res["rows"]}
        hits = {g for g, r in rows.items() if r["fdr"] < 0.05}
        planted = {f"g{i}" for i in range(100)}
        fdp.append(len(hits - planted) / max(len(hits), 1))
        power.append(len(hits & planted) / 100)
        null = [r["p"] for g, r in rows.items() if g not in planted]
        null05.append(np.mean(np.asarray(null) < 0.05))
        assert stats.kstest(null, "uniform").pvalue > 1e-4
    assert np.mean(power) > 0.7 and np.mean(fdp) < 0.10 and 0.04 < np.mean(null05) < 0.07
    assert res["donors_per_stage"]["o"] == 2 and res["prior_df"] > 0


def test_de_with_no_signal_calls_almost_nothing():
    rng = np.random.default_rng(1)
    res = pseudobulk_de(_counts(np.zeros(2000), rng), [f"g{i}" for i in range(2000)], STAGES, baseline="y", contrast="o")
    assert sum(r["fdr"] < 0.05 for r in res["rows"]) <= 3
    with pytest.raises(ValueError):
        pseudobulk_de(_counts(np.zeros(50), rng), [f"g{i}" for i in range(50)], STAGES, baseline="y", contrast="nope")


def test_string_ids_map_through_gencode_and_low_scores_are_dropped(tmp_path):
    src = write_network_sources(tmp_path)
    proteins = protein_symbols(src["gencode_mouse"])
    assert proteins["ENSMUSP00000000004"] == "Gene4" and len(proteins) == 60
    net = load_links(src["string_mouse"], proteins, min_score=700)
    assert ("GENE0", "GENE4") in net["edges"] and ("GENE0", "GENE30") not in net["edges"]  # score 150 is below the cut
    assert net["proteins_in_file"] == net["proteins_mapped"] + 1  # one id is not in GENCODE and is counted, not guessed


def test_a_planted_module_beats_degree_matched_random_sets(tmp_path):
    src = write_network_sources(tmp_path)
    net = load_links(src["string_mouse"], protein_symbols(src["gencode_mouse"]), min_score=700)
    background = [f"GENE{i}" for i in range(60)]
    planted = interaction_enrichment(["GENE0", "GENE1", "GENE4", "GENE5"], background, net["adjacency"], n_random=300, seed=1)
    assert planted["tested"] and planted["observed_edges"] == 6 and planted["p"] < 0.05 and planted["ratio"] > 3
    other = interaction_enrichment(["GENE10", "GENE20", "GENE33", "GENE47"], background, net["adjacency"], n_random=300, seed=1)
    assert other["p"] > 0.05
    too_few = interaction_enrichment(["GENE0", "GENE1"], background, net["adjacency"], n_random=10, seed=1)
    assert not too_few["tested"] and "need at least 3" in too_few["reason"]
    assert components(["A", "B", "C", "D"], [("A", "B"), ("B", "C")]) == [["A", "B", "C"]]


def test_gwas_trait_groups_use_genome_wide_significance_and_exact_matches(tmp_path):
    src = write_network_sources(tmp_path)
    out = gwas_genes(src["gwas"], {"longevity": ["longevity"], "ageing": ["=aging"], "brain": ["aging"]}, p_max=5e-8)
    g = out["groups"]
    assert g["longevity"]["genes"] == ["GENE1"]  # GENE2 is only at 1e-6
    assert g["ageing"]["genes"] == ["GENE1", "GENE9"]  # an intergenic hit names both flanking genes
    assert "GENE3" in g["brain"]["genes"]  # "aging" as a phrase also matches "neuroimaging": why the exact form exists
    o = overlap({"A", "B", "C"}, {chr(65 + i) for i in range(20)}, {"A", "B", "Z"})
    assert o["overlap"] == 2 and o["trait_genes_in_background"] == 2 and o["p"] == pytest.approx(stats.hypergeom.sf(1, 20, 2, 3))
    assert np.allclose(bh([0.01, 0.04, 0.03]), [0.03, 0.04, 0.04])


def _setup_reference(client, roots):
    paths = write_reference(roots["data"])
    net = write_network_sources(roots["data"])
    paths["gencode_mouse"] = net["gencode_mouse"]  # 60 genes with protein ids, so the STRING links map
    for key, path in paths.items():
        _register(client, DATASET_NAMES[key], path)
    _register(client, "string_mouse", net["string_mouse"])
    _register(client, "gwas_catalog_associations", net["gwas"])
    run_workflow(client, "genomics.build_reference_index", {})


def _register(client, name, path):
    d = client.post("/api/v1/datasets", json={"name": name, "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice"))
    assert d.status_code == 201, d.text
    v = client.post(f"/api/v1/datasets/{d.json()['id']}/versions", json={"version": "1", "path": str(path)}, headers=auth("alice"))
    assert v.status_code == 201, v.text
    return v.json()["id"]


DE = {"contrast_stage": "24 months", "min_donors_per_stage": 2}


def test_de_and_network_workflows_and_api(client, roots, h5ad_path):
    assert client.get("/api/v1/genomics/de", headers=auth("alice")).json()["available"] is False
    assert client.get("/api/v1/genomics/networks", headers=auth("alice")).json()["available"] is False
    _setup_reference(client, roots)
    register_synthetic(client, h5ad_path)
    run_workflow(client, "data.harmonised_pseudobulk", {}, {"min_cells": 5, "min_shared_genes": 10})
    run_workflow(client, "genomics.pseudobulk_de", {}, DE)
    de = client.get("/api/v1/genomics/de", headers=auth("alice")).json()
    assert de["available"] and de["n_contexts"] == 2 and "volcano" not in de["contexts"][0]
    hep = client.get("/api/v1/genomics/de/context", params={"key": "synthetic_liver|hepatocyte"}, headers=auth("alice")).json()
    up = {g["symbol"] for g in hep["top_up"]}
    down = {g["symbol"] for g in hep["top_down"]}
    assert {"Gene4", "Gene5"} <= up and {"Gene0", "Gene1"} <= down  # the planted stage genes, in the right direction
    assert client.get("/api/v1/genomics/de/context", params={"key": "synthetic_liver|nope"}, headers=auth("alice")).status_code == 404
    run_workflow(client, "genomics.network_genetics", {}, {"min_hits": 3, "n_random": 200})
    nets = client.get("/api/v1/genomics/networks", headers=auth("alice")).json()
    assert nets["available"] and nets["string"]["mapping_coverage"] > 0.98
    one = client.get("/api/v1/genomics/networks/context", params={"key": "synthetic_liver|hepatocyte"}, headers=auth("alice")).json()
    assert one["enrichment"]["tested"] and one["enrichment"]["p"] < 0.05 and one["subnetwork"]["components"][0]["size"] >= 4
    lon = next(t for t in one["tests"] if t["group"] == "longevity")
    assert lon["genes"] == ["GENE1"]  # GENE1 -> Gene1 through MGI, and Gene1 is a hit
