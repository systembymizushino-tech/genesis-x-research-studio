"""Domain 01 audits: cell QC, doublets, batch diagnostics, harmonisation, compatibility and methylation arrays."""
import gzip

import numpy as np
import pytest
from scipy import sparse

from modules.domain_01_biological_data.batch import cramers_v, diagnose, mixing
from modules.domain_01_biological_data.cellqc import cell_qc
from modules.domain_01_biological_data.doublets import doublet_scores, otsu, separation
from modules.domain_01_biological_data.embedding import embed
from modules.domain_01_biological_data.harmonise import compare, load_cell_ontology, map_cell_types, parse_stage
from modules.domain_01_biological_data.methylation import methylation_qc, read_series_matrix
from tests.support import auth, register_synthetic, run_workflow


def two_types(n_per=150, genes=200, seed=0):
    """Two clearly different cell types in each of three donors; returns counts, donors, types."""
    rng = np.random.default_rng(seed)
    rows, donors, types = [], [], []
    for d in ("d1", "d2", "d3"):
        for t, block in (("A", slice(0, 40)), ("B", slice(40, 80))):
            for _ in range(n_per):
                mu = np.full(genes, 2.0)
                mu[block] = 30.0
                rows.append(rng.poisson(mu))
                donors.append(d)
                types.append(t)
    return np.asarray(rows, dtype=float), np.asarray(donors), np.asarray(types)


def test_cell_qc_flags_low_libraries_within_donor_and_reports_missing_metrics():
    X, donors, types = two_types()
    X[[0, 5, 400]] = np.round(X[[0, 5, 400]] * 0.02)
    names = [f"Gene{i}" for i in range(X.shape[1] - 2)] + ["mt-Co1", "mt-Nd1"]
    X[:, -2:] = 0
    qc = cell_qc(sparse.csr_matrix(X), names, donors, types)
    flagged = set(np.flatnonzero(qc["_per_cell"]["outlier"]))
    assert {0, 5, 400} <= flagged and len(flagged) < 20
    assert qc["available"]["pct_mito"] is False and "carry no counts" in qc["notes"][0]
    assert qc["available"]["pct_ercc"] is False and qc["features"]["ercc"] == 0
    assert {r["donor_id"] for r in qc["per_donor"]} == {"d1", "d2", "d3"}


def test_planted_heterotypic_doublets_score_higher_than_singlets():
    X, donors, types = two_types()
    rng = np.random.default_rng(1)
    pairs = [(d, i, j) for d in ("d1", "d2", "d3")
             for i, j in zip(rng.choice(np.flatnonzero((donors == d) & (types == "A")), 8, replace=False),
                             rng.choice(np.flatnonzero((donors == d) & (types == "B")), 8, replace=False), strict=True)]
    n = len(X)
    X = np.vstack([X] + [X[i] + X[j] for _, i, j in pairs])
    donors = np.concatenate([donors, [d for d, _, _ in pairs]])
    planted = list(range(n, len(X)))
    res = doublet_scores(sparse.csr_matrix(X), donors, expected_rate=0.05, min_cells=100, seed=0)
    score, called = res["_per_cell"]["score"], res["_per_cell"]["called"]
    singlets = np.setdiff1d(np.arange(len(X)), planted)
    assert np.median(score[planted]) > np.percentile(score[singlets], 90)
    assert called[planted].mean() >= 0.6 and called[singlets].mean() <= 0.08  # homotypic simulated doublets sit among singlets
    assert res["donors_scored"] == 3 and all(p["detectable_fraction"] > 0 for p in res["per_donor"])


def test_a_single_mode_of_simulated_scores_sets_no_threshold():
    rng = np.random.default_rng(5)
    one = rng.normal(0.1, 0.03, 600)
    two = np.concatenate([rng.normal(0.05, 0.02, 400), rng.normal(0.7, 0.05, 200)])
    assert separation(one) == 0.0 and separation(two) > 5


def test_too_few_cells_are_not_scored_for_doublets():
    X, donors, _ = two_types(n_per=20)
    res = doublet_scores(sparse.csr_matrix(X), donors, min_cells=100)
    assert res["donors_scored"] == 0 and all(not p["scored"] for p in res["per_donor"]) and res["n_scored"] == 0


def test_otsu_splits_two_modes():
    v = np.concatenate([np.random.default_rng(0).normal(0.1, 0.02, 500), np.random.default_rng(1).normal(0.8, 0.05, 500)])
    assert 0.2 < otsu(v) < 0.7


def test_batch_diagnostics_see_a_donor_effect_and_nesting():
    rng = np.random.default_rng(3)
    rows, donors, stages = [], [], []
    for k, d in enumerate(["y1", "y2", "o1", "o2"]):
        shift = rng.normal(0, 1, 200) * 6
        for _ in range(120):
            rows.append(rng.poisson(np.maximum(8 + shift, 0.5)))
            donors.append(d)
            stages.append("young" if d.startswith("y") else "old")
    X = sparse.csr_matrix(np.asarray(rows, dtype=float))
    e = embed(X, n_top=150, n_components=10)
    depot = ["a" if i % 2 else "b" for i in range(len(donors))]
    rep = diagnose(e["scores"], e["explained_variance_ratio"], donors=donors, covariates={"stage": stages, "depot": depot, "constant": ["x"] * len(donors)},
                   cell_types=["hep"] * len(donors), depth=np.asarray(X.sum(1)).ravel(), min_cells=50, k=15)
    assert rep["confounding"]["nested_in_donor"] == {"stage": True, "depot": False}  # a constant column is dropped; depot varies within donors
    assert [r["a"] for r in rep["confounding"]["cramers_v"]] == [] and set(rep["donor_table"][0]) == {"donor_id", "stage"}
    w = rep["within_cell_type"][0]
    assert w["variance_explained"]["donor"]["weighted_r2"] > w["variance_explained"]["stage"]["weighted_r2"]
    assert w["mixing"]["donor"]["ratio"] > 2
    shuffled = mixing(e["scores"], np.random.default_rng(0).permutation(donors), k=15)
    assert 0.7 < shuffled["ratio"] < 1.3
    assert cramers_v(["a", "a", "b", "b"], ["x", "x", "y", "y"]) == pytest.approx(1.0)


def test_stage_labels_harmonise_to_months():
    assert parse_stage("18 month-old stage")["canonical"] == parse_stage("18-month-old stage")["canonical"] == "18 months"
    s = parse_stage("20 month-old stage and over")
    assert s["months"] == 20 and s["open_upper"] and s["canonical"] == "20+ months"
    assert parse_stage("1-week-old stage")["months"] == pytest.approx(0.23, abs=0.01)
    assert parse_stage("unknown")["months"] is None


def test_cell_types_map_by_exact_name_or_synonym_only(tmp_path):
    obo = tmp_path / "cl.obo"
    obo.write_text("[Term]\nid: CL:0000182\nname: hepatocyte\nsynonym: \"liver cell\" EXACT []\n\n[Term]\nid: CL:0000999\nname: old thing\nis_obsolete: true\n", encoding="utf-8")
    index = load_cell_ontology(obo)
    rows = {r["label"]: r["cl_id"] for r in map_cell_types(["hepatocyte", "Liver cell", "hepatocytes", "old thing"], index)}
    assert rows == {"hepatocyte": "CL:0000182", "Liver cell": "CL:0000182", "hepatocytes": None, "old thing": None}


def profile(**kw):
    base = {"feature_ids": [f"ENSMUSG{i:011d}" for i in range(100)], "organism": "Mus musculus", "assays": ["Smart-seq2"], "census_dataset_ids": ["x"],
            "stages": [parse_stage("3 month-old stage"), parse_stage("18 month-old stage")], "donors": ["a", "b", "c"], "cell_types": ["hepatocyte"], "permitted_uses": ["research"]}
    return base | kw


def test_compatibility_requirements_per_use():
    liver = profile()
    adipose = profile(stages=[parse_stage("3-month-old stage"), parse_stage("18-month-old stage")], census_dataset_ids=["y"], cell_types=["B cell"])
    r = compare(liver, adipose)
    assert r["shared_stages"] == ["3 months", "18 months"] and r["shared_donors"] == ["a", "b", "c"]
    assert r["uses"]["pool"]["ok"] and r["uses"]["paired_cross_tissue"]["ok"]
    assert not r["uses"]["independent_replication"]["ok"] and set(r["uses"]["independent_replication"]["unmet"]) == {"cell_types", "donors_distinct"}
    other = profile(donors=["x", "y"], census_dataset_ids=["z"], feature_ids=[f"ENSMUSG{i:011d}" for i in range(50, 150)])
    r = compare(liver, other)
    assert "genes" in r["uses"]["independent_replication"]["unmet"] and r["gene_jaccard"] == pytest.approx(50 / 150)


def geo(path, n_probes=6, declared=None, bad_value=False):
    ages = [30, 45, 60, 75]
    lines = ["!Series_title\t\"Synthetic methylation\"", "!Series_contact_email\t\"someone@example.org\"",
             "!Sample_title\t" + "\t".join(f'"s{i}"' for i in range(4)), "!Sample_geo_accession\t" + "\t".join(f'"GSM{i}"' for i in range(4)),
             "!Sample_contact_email\t" + "\t".join('"someone@example.org"' for _ in range(4)), "!Sample_platform_id\t" + "\t".join('"GPL13534"' for _ in range(4)),
             "!Sample_characteristics_ch1\t" + "\t".join(f'"age (y): {a}"' for a in ages), "!Sample_characteristics_ch1\t" + "\t".join(f'"gender: {g}"' for g in "FMFM"),
             "!Sample_data_row_count\t" + "\t".join(f'"{declared or n_probes}"' for _ in range(4)), "!series_matrix_table_begin",
             '"ID_REF"\t' + "\t".join(f'"GSM{i}"' for i in range(4))]
    rng = np.random.default_rng(0)
    for p in range(n_probes):
        vals = [f"{v:.4f}" for v in rng.choice([0.05, 0.95], 4) + rng.normal(0, 0.01, 4)]
        if p == 1:
            vals[2] = "null"
        if bad_value and p == 2:
            vals[0] = "3.5"
        lines.append(f'"cg{p:08d}"\t' + "\t".join(vals))
    lines.append("!series_matrix_table_end")
    with gzip.open(path, "wt") as f:
        f.write("\n".join(lines) + "\n")
    return path


def test_series_matrix_parsing_drops_contact_fields_and_types_characteristics(tmp_path):
    parsed = read_series_matrix(geo(tmp_path / "m.txt.gz", n_probes=30))
    assert parsed["beta"].shape == (30, 4) and np.isnan(parsed["beta"][1, 2])
    s = parsed["samples"][1]
    assert s["age_y"] == 45 and s["gender"] == "M" and not any("email" in k or "contact" in k for k in s)
    assert "contact_email" not in parsed["series"]
    qc = methylation_qc(parsed)
    assert qc["status"] == "passed" and qc["age_column"] == "age_y" and qc["metadata"]["age_y"]["max"] == 75
    assert "someone@example.org" not in str(qc)


def test_series_matrix_qc_fails_on_truncation_and_non_betas(tmp_path):
    assert methylation_qc(read_series_matrix(geo(tmp_path / "t.txt.gz", declared=10)))["status"] == "failed"
    assert methylation_qc(read_series_matrix(geo(tmp_path / "b.txt.gz", bad_value=True)))["status"] == "failed"


SMALL = {"min_cells_for_doublets": 20, "n_variable_genes": 50, "n_pcs": 10, "k_neighbours": 10, "min_cells_per_cell_type": 20, "max_points": 100}


def test_audit_compatibility_pseudobulk_and_methylation_workflows(client, roots, h5ad_path, tmp_path):
    assert client.get("/api/v1/datasets/compatibility", headers=auth("alice")).json()["available"] is False
    version = register_synthetic(client, h5ad_path)
    assert client.get(f"/api/v1/datasets/audits/{version}", headers=auth("alice")).json()["available"] is False
    run = run_workflow(client, "data.single_cell_audit", {"dataset_version_id": version}, SMALL)
    audit = client.get(f"/api/v1/datasets/audits/{version}", headers=auth("alice")).json()
    assert audit["available"] and audit["run_id"] == run["id"] and audit["n_cells"] == 225
    assert audit["batch"]["confounding"]["nested_in_donor"]["development_stage"] is True
    assert len(audit["embedding"]["points"]) == 100 and audit["doublets"]["donors_scored"] == 9
    assert client.get("/api/v1/datasets/audits", headers=auth("alice")).json()["count"] == 1
    from modules.domain_01_biological_data.synthetic import write_h5ad

    second = write_h5ad(roots["data"] / "synthetic-2.h5ad", seed=11)
    d = client.post("/api/v1/datasets", json={"name": "synthetic_other", "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice")).json()
    client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(second)}, headers=auth("alice"))
    run_workflow(client, "data.compatibility", {})
    comp = client.get("/api/v1/datasets/compatibility", headers=auth("alice")).json()
    assert len(comp["datasets"]) == 2 and len(comp["pairs"]) == 1
    pair = comp["pairs"][0]
    assert pair["uses"]["paired_cross_tissue"]["ok"] and "donors_distinct" in pair["uses"]["independent_replication"]["unmet"]
    run_workflow(client, "data.harmonised_pseudobulk", {}, {"min_cells": 5, "min_shared_genes": 10})
    pb = client.get("/api/v1/datasets/pseudobulk", headers=auth("alice")).json()
    assert pb["available"] and pb["n_profiles"] == 36 and pb["n_genes_shared"] == 60
    assert {p["stage"] for p in pb["profiles"]} == {"3 months", "18 months", "24 months"}
    m = geo(roots["data"] / "geo.txt.gz", n_probes=30)
    d = client.post("/api/v1/datasets", json={"name": "synthetic_geo", "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice")).json()
    v = client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(m)}, headers=auth("alice")).json()
    run_workflow(client, "data.methylation_qc", {"dataset_version_id": v["id"]})
    meth = client.get("/api/v1/datasets/methylation", headers=auth("alice")).json()
    assert meth["available"] and meth["n_samples"] == 4 and meth["qc_status"] == "passed"
