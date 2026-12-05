"""Domain 02 beyond the classifier: gene-set scores against random sets, the epigenetic clock, and the
atlas, senescence and tissue-signature workflows."""
import gzip
import zipfile

import numpy as np
import pytest

from modules.domain_02_age_x import clock as C
from modules.domain_02_age_x.genesets import score_sets
from modules.domain_03_omni_genome_x.fixtures import DATASET_NAMES, write_reference
from tests.support import auth, register_synthetic, run_workflow

MONTHS = np.asarray([3.0] * 5 + [18.0] * 5 + [24.0] * 5)


def _z(n_genes=400, seed=0, shift=0.0, planted=()):
    """Donor x gene z-scores; every gene drifts with age by ``shift`` (a global effect), planted genes by more."""
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, (len(MONTHS), n_genes)) + shift * (MONTHS[:, None] - MONTHS.mean()) / MONTHS.std()
    for g in planted:
        X[:, g] += 2.0 * (MONTHS - MONTHS.mean()) / MONTHS.std()
    Z = (X - X.mean(0)) / X.std(0, ddof=1)
    genes = [f"G{i}" for i in range(n_genes)]
    return Z, genes, rng.normal(5, 1, n_genes)


def test_a_planted_set_is_beyond_random_and_a_global_shift_is_not():
    Z, genes, mean = _z(planted=range(10))
    out = score_sets(Z, genes, mean, MONTHS, {"planted": {f"G{i}" for i in range(10)}, "other": {f"G{i}" for i in range(100, 110)},
                                              "tiny": {"G1", "G2"}}, n_random=300, n_perm=499, seed=1)
    assert out["planted"]["beyond_random"] and out["planted"]["rho"] > 0.7 and out["planted"]["p"] < 0.01
    assert not out["other"]["beyond_random"]
    assert not out["tiny"]["scored"] and "need 5" in out["tiny"]["reason"]
    Z, genes, mean = _z(shift=-0.8, seed=2)  # every gene falls with age: a set falls too, but no more than random sets
    shifted = score_sets(Z, genes, mean, MONTHS, {"any": {f"G{i}" for i in range(20, 40)}}, n_random=300, n_perm=499, seed=3)["any"]
    assert shifted["rho"] < -0.3 and shifted["random_rho_median"] < -0.3 and not shifted["beyond_random"]


def test_up_and_down_are_relative_to_random_sets_not_the_sign_of_rho():
    from modules.domain_02_age_x.mechanisms import direction_counts

    scored = [{"beyond_random": True, "rho": -0.1, "random_percentile": 0.99},   # falls, but far less than random sets
              {"beyond_random": True, "rho": -0.8, "random_percentile": 0.01},
              {"beyond_random": False, "rho": 0.4, "random_percentile": 0.9}]
    assert direction_counts(scored) == {"up_beyond_random": 1, "down_beyond_random": 1}


def _betas(n=120, probes=600, seed=0, signal=30):
    rng = np.random.default_rng(seed)
    age = rng.uniform(20, 90, n)
    B = rng.beta(2, 2, (probes, n)).astype(np.float32)
    for i in range(signal):
        B[i] = np.clip(0.5 + 0.005 * (1 if i % 2 else -1) * (age - 55) + rng.normal(0, 0.02, n), 0, 1)
    return B, age


def test_clock_finds_planted_cpgs_and_has_no_skill_on_random_ages():
    B, age = _betas()
    res = C.nested_clock(B, age, outer_folds=5, inner_folds=3, top_k=100, max_missing=0.05, l1_ratio=0.5, n_alphas=15, seed=1)
    m = C.metrics(age, res["oof"])
    assert m["mae"] < 3 and m["pearson_r"] > 0.97
    assert sum(1 for p in res["selection_counts"] if p < 30) >= 25
    null = np.random.default_rng(9).uniform(20, 90, len(age))
    res0 = C.nested_clock(B, null, outer_folds=5, inner_folds=3, top_k=100, max_missing=0.05, l1_ratio=0.5, n_alphas=15, seed=1)
    m0 = C.metrics(null, res0["oof"])
    assert m0["r2"] < 0.1 and abs(m0["pearson_r"] or 0) < 0.3


def test_clock_screening_and_fitting_never_see_held_out_samples():
    B, age = _betas(n=80, probes=300)
    train = np.arange(60)
    a = C.fit(B, train, age[train], top_k=50, max_missing=0.05, l1_ratio=0.5, inner_folds=3, n_alphas=10, seed=0)
    B2 = B.copy()
    B2[:, 60:] = 1 - B2[:, 60:]  # scramble the held-out samples completely
    b = C.fit(B2, train, age[train], top_k=50, max_missing=0.05, l1_ratio=0.5, inner_folds=3, n_alphas=10, seed=0)
    assert np.array_equal(a["probes"], b["probes"]) and np.allclose(a["coef"], b["coef"]) and a["intercept"] == pytest.approx(b["intercept"])


def test_acceleration_removes_regression_to_the_mean_and_groups_are_compared():
    actual = np.linspace(20, 90, 50)
    predicted = 55 + 0.8 * (actual - 55)  # shrunk towards the mean
    acc = C.acceleration(actual, predicted)
    assert acc["slope"] == pytest.approx(0.8) and np.allclose(acc["adjusted"], 0, atol=1e-9) and acc["raw"][0] > 0 > acc["raw"][-1]
    g = C.compare_groups(np.r_[np.ones(10), np.zeros(10)], ["M"] * 10 + ["F"] * 10)
    assert g["levels"]["M"]["mean"] == 1 and g["levels"]["F"]["mean"] == 0 and g["difference"] == pytest.approx(-1.0) and g["test"] == "Welch t-test"
    folds = C.stratified_folds(np.arange(100.0), 5, 0)
    assert all(np.bincount(folds[i * 5:(i + 1) * 5], minlength=5).tolist() == [1] * 5 for i in range(20))  # each age block is spread over all folds


def _series_matrix(path, n=90, probes=400, seed=1):
    rng = np.random.default_rng(seed)
    age = np.round(rng.uniform(20, 90, n))
    sex = rng.choice(["F", "M"], n)
    group = np.where(np.arange(n) % 3 == 0, "Hispanic", "Caucasian")
    lines = ["!Series_title\t\"Synthetic methylation clock\"", "!Sample_title\t" + "\t".join(f'"s{i}"' for i in range(n)),
             "!Sample_geo_accession\t" + "\t".join(f'"GSM{i}"' for i in range(n)), "!Sample_platform_id\t" + "\t".join('"GPL13534"' for _ in range(n)),
             "!Sample_characteristics_ch1\t" + "\t".join(f'"age (y): {int(a)}"' for a in age), "!Sample_characteristics_ch1\t" + "\t".join(f'"gender: {s}"' for s in sex),
             "!Sample_characteristics_ch1\t" + "\t".join(f'"ethnicity: {g}"' for g in group), "!Sample_characteristics_ch1\t" + "\t".join(f'"source: site{i % 2}"' for i in range(n)),
             "!Sample_data_row_count\t" + "\t".join(f'"{probes}"' for _ in range(n)), "!series_matrix_table_begin", '"ID_REF"\t' + "\t".join(f'"GSM{i}"' for i in range(n))]
    for p in range(probes):
        v = np.clip(0.5 + (0.006 * (1 if p % 2 else -1) * (age - 55) if p < 20 else 0) + rng.normal(0, 0.03 if p < 20 else 0.1, n), 0.001, 0.999)
        lines.append(f'"cg{p:08d}"\t' + "\t".join(f"{x:.4f}" for x in v))
    lines.append("!series_matrix_table_end")
    with gzip.open(path, "wt") as f:
        f.write("\n".join(lines) + "\n")
    return path


def _register(client, name, path):
    d = client.post("/api/v1/datasets", json={"name": name, "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice"))
    assert d.status_code == 201, d.text
    v = client.post(f"/api/v1/datasets/{d.json()['id']}/versions", json={"version": "1", "path": str(path)}, headers=auth("alice"))
    assert v.status_code == 201, v.text
    return v.json()["id"]


CLOCK = {"outer_folds": 4, "inner_folds": 3, "top_k": 60, "n_alphas": 10}


def test_methylation_clock_workflow_needs_a_passed_qc_and_reports_held_out_error(client, roots):
    assert client.get("/api/v1/aging/clock", headers=auth("alice")).json()["available"] is False
    version = _register(client, "synthetic_methylation", _series_matrix(roots["data"] / "meth.txt.gz"))
    r = client.post("/api/v1/workflows/runs", json={"workflow_id": "aging.methylation_clock", "inputs": {"dataset_version_id": version}, "parameters": CLOCK},
                    headers=auth("alice"))
    blocked = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth("alice")).json()
    assert blocked["state"] == "failed" and "no successful methylation QC" in blocked["error"]["message"]
    run_workflow(client, "data.methylation_qc", {"dataset_version_id": version})
    run_workflow(client, "aging.methylation_clock", {"dataset_version_id": version}, CLOCK)
    clock = client.get("/api/v1/aging/clock", headers=auth("alice")).json()
    assert clock["available"] and clock["matrix_verified"] and clock["n_samples"] == 90
    assert clock["metrics"]["mae"] < clock["baseline"]["mae"] / 2 and clock["metrics"]["pearson_r"] > 0.9
    ran = {t["train_on"]: t for t in clock["transfer"]}
    assert ran["Caucasian"]["mae"] < 10 and ran["Hispanic"]["skipped"] and "need at least 50" in ran["Hispanic"]["reason"]  # 30 samples are too few to train on
    assert clock["acceleration_by"]["sex"]["raw"]["test"] == "Welch t-test" and "site" in clock["acceleration_by"]
    assert all(c["cpg"] < "cg00000020" for c in clock["final_model"]["top"][:5])  # the largest coefficients are planted CpGs
    assert len(clock["predictions"]) == 90 and {"acceleration", "adjusted_acceleration", "fold"} <= set(clock["predictions"][0])


def _cellage(root):
    a = root / "cellage.zip"
    with zipfile.ZipFile(a, "w") as z:
        z.writestr("cellage3.tsv", "Entrez ID\tGene symbol\tGene name\tCancer Cell\tType of senescence\tSenescence Effect\tReference\n1\tGENE1\tone\tNo\tUnclear\tInduces\t1\n")
    b = root / "signatures.zip"
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("signatures1.csv", '"gene_symbol";"gene_name";"entrez_id";"total";"ovevrexp";"underexp";"p_value"\n"GENE1";"one";"1";"10";"9";"1";"0.001"\n')
    return a, b


def test_atlas_senescence_and_signature_workflows_report_what_they_cannot_score(client, roots, h5ad_path):
    for path in ("/api/v1/aging/atlas", "/api/v1/aging/senescence", "/api/v1/aging/signatures"):
        assert client.get(path, headers=auth("alice")).json()["available"] is False
    for key, path in write_reference(roots["data"]).items():
        _register(client, DATASET_NAMES[key], path)
    run_workflow(client, "genomics.build_reference_index", {})
    register_synthetic(client, h5ad_path)
    run_workflow(client, "data.harmonised_pseudobulk", {}, {"min_cells": 5, "min_shared_genes": 10})
    run_workflow(client, "aging.mechanism_atlas", {}, {"n_random": 20, "n_permutations": 99})
    atlas = client.get("/api/v1/aging/atlas", headers=auth("alice")).json()
    assert len(atlas["hallmarks"]) == 12
    dna = next(h for h in atlas["hallmarks"] if h["id"] == "genomic_instability")
    assert dna["missing_terms"] == ["DNA repair"] and dna["evidence"]["genes"] == 0 and dna["summary"]["contexts_scored"] == 0  # absent from the synthetic GO, so not scored
    assert next(h for h in atlas["hallmarks"] if h["id"] == "dysbiosis")["no_source"]
    a, b = _cellage(roots["data"])
    _register(client, "cellage_genes", a)
    _register(client, "cellage_signatures", b)
    run_workflow(client, "aging.senescence_scores", {}, {"n_random": 20, "n_permutations": 99})
    sen = client.get("/api/v1/aging/senescence", headers=auth("alice")).json()
    inducers = next(s for s in sen["sets"] if s["id"] == "cellage_inducers")
    assert inducers["human_genes"] == 1 and inducers["mouse_genes"] == 1 and sen["sasp_available"] is False
    assert all(not c["sets"]["cellage_inducers"]["scored"] for c in sen["contexts"])  # one gene is below the five a set needs
    run_workflow(client, "genomics.pseudobulk_de", {}, {"contrast_stage": "24 months"})
    run_workflow(client, "aging.tissue_signatures", {}, {"min_hits": 2, "min_tissues_shared": 1})
    sig = client.get("/api/v1/aging/signatures", headers=auth("alice")).json()
    assert sig["available"] and sig["n_genes_significant"] >= 4 and {g["gene"] for g in sig["shared"]} >= {"Gene4", "Gene5"}
