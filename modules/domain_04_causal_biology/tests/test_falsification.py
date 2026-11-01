"""Domain D: the Scientific Falsification Engine on synthetic data with and without an age signal."""
from collections import Counter

import numpy as np
import pytest

from modules.domain_04_causal_biology import falsification as F
from tests.support import assert_result_schemas, auth, synthetic_counts


def _pseudobulk(signal: float):
    from modules.domain_02_age_x.evaluation import pseudobulk

    X, labels, donors, cell_types, genes = synthetic_counts(signal=signal)
    bulk = pseudobulk(X, labels, donors, cell_types, cell_type="hepatocyte")
    return bulk, genes, (X, labels, donors, cell_types)


def test_label_assignments_are_exhaustive_and_distinct():
    labels = ["a"] * 4 + ["b"] * 3 + ["c"] * 2  # the TMS liver layout
    assignments, exact = F.label_assignments(labels, max_exact=5000, n_random=10, seed=1)
    assert exact and len(assignments) == F.count_labelings(labels) == 1260
    assert len({tuple(a) for a in assignments}) == 1260 and all(Counter(a) == Counter(labels) for a in assignments)
    sampled, exact = F.label_assignments(labels, max_exact=100, n_random=10, seed=1)
    assert not exact and len(sampled) == 11 and sampled[0] == labels  # the true assignment is always included


def test_null_pipeline_reproduces_age_x_exactly():
    from genesis_x_data.harmonization import normalize_gene_names
    from modules.domain_02_age_x.evaluation import gene_stability_audit, pseudobulk_leave_one_donor_out
    from modules.domain_02_age_x.model import log1p_cpm

    bulk, genes, _ = _pseudobulk(signal=25.0)
    accuracy, every = F.lodo_statistics(log1p_cpm(bulk["profiles"]), bulk["labels"], bulk["donors"], normalize_gene_names(genes), max_features=6, seed=42)
    reference = pseudobulk_leave_one_donor_out(bulk["profiles"], bulk["labels"], bulk["donors"], genes, max_features=6, seed=42)
    stability = gene_stability_audit(bulk["profiles"], bulk["labels"], bulk["donors"], genes, top_k=6)
    assert accuracy == pytest.approx(np.mean([p["correct"] for p in reference["predictions"]]))
    assert len(every) == stability["summary"]["genes_selected_in_every_fold"]


def test_permutation_tests_separate_signal_from_noise():
    strong, genes, _ = _pseudobulk(signal=25.0)
    out = F.permutation_tests(strong["profiles"], strong["labels"], strong["donors"], genes, max_features=6, max_exact=0, n_random=59, seed=3)
    accuracy = next(t for t in out["tests"] if t["id"] == "label_permutation_accuracy")
    assert out["observed_accuracy"] == 1.0 and accuracy["verdict"] == F.SURVIVED and accuracy["p_value"] < 0.05
    assert sum(accuracy["null"]["histogram"]["counts"]) == 60

    noise, genes, _ = _pseudobulk(signal=0.0)
    out = F.permutation_tests(noise["profiles"], noise["labels"], noise["donors"], genes, max_features=6, max_exact=0, n_random=59, seed=3)
    assert next(t for t in out["tests"] if t["id"] == "label_permutation_accuracy")["verdict"] == F.FALSIFIED


def test_matched_random_sets_keep_size_and_expression_profile():
    expression = {f"G{i}": float(i) for i in range(200)}
    hits = ["G1", "G2", "G150", "G199"]
    sets = F.matched_random_sets(hits, expression, n_sets=25, seed=0)
    decile = lambda g: min(int(expression[g] // 20), 9)  # 20 genes per decile here
    assert all(len(s) == 4 and len(set(s)) == 4 for s in sets)
    assert all(sorted(decile(g) for g in s) == sorted(decile(h) for h in hits) for s in sets)


def test_design_checks():
    assert F.cramers_v({"young": Counter(male=3), "old": Counter(female=3)}) == pytest.approx(1.0)
    balanced = F.sex_confounding({"a": "m", "b": "f", "c": "m", "d": "f"}, {"a": "young", "b": "young", "c": "old", "d": "old"})
    assert balanced["verdict"] == F.SURVIVED and balanced["observed"] == pytest.approx(0.0)
    tms = F.sex_confounding({"y1": "male", "y2": "female", "m1": "male", "m2": "female", "o1": "male", "o2": "male"},
                            {"y1": "3m", "y2": "3m", "m1": "18m", "m2": "18m", "o1": "24m", "o2": "24m"})
    assert tms["verdict"] == F.FALSIFIED and tms["details"]["single_sex_groups"] == ["24m"]
    assert F.sex_confounding({"a": "f", "b": "f"}, {"a": "x", "b": "y"})["verdict"] == F.SURVIVED  # one sex: no confounding, narrower scope

    _, _, (X, labels, donors, cell_types) = _pseudobulk(signal=25.0)
    comp = F.composition_baseline(cell_types, donors, labels, expression_accuracy=1.0)
    assert comp["verdict"] == F.SURVIVED and comp["details"]["composition_accuracy"] < 1.0


def test_preregistration_hash_depends_on_settings():
    a = F.preregister(["label_permutation_accuracy"], {"seed": 1})
    assert a["sha256"] == F.preregister(["label_permutation_accuracy"], {"seed": 1})["sha256"]
    assert a["sha256"] != F.preregister(["label_permutation_accuracy"], {"seed": 2})["sha256"]
    with pytest.raises(ValueError):
        F.preregister(["no_such_test"], {})


def test_falsification_workflow_and_evidence_end_to_end(client, roots, h5ad_path):
    d = client.post("/api/v1/datasets", json={"name": "synthetic_liver", "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth("alice")).json()
    v = client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(h5ad_path)}, headers=auth("alice")).json()
    assert client.get("/api/v1/causal/falsification", headers=auth("alice")).json()["available"] is False
    r = client.post("/api/v1/workflows/runs", headers=auth("alice"), json={
        "workflow_id": "causal.falsification_battery", "inputs": {"dataset_version_id": v["id"]},
        "parameters": {"max_features": 6, "max_exact": 0, "n_random": 39, "n_gene_sets": 9, "n_jobs": 1}})
    assert r.status_code == 202, r.text
    run = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth("alice")).json()
    assert run["state"] == "succeeded", run.get("error")
    assert assert_result_schemas(client, run["id"]) == 1  # falsification-report.json matches schemas.FalsificationReport

    report = client.get("/api/v1/causal/falsification", headers=auth("alice")).json()
    verdicts = {t["id"]: t["verdict"] for t in report["tests"]}
    assert verdicts["label_permutation_accuracy"] == "survived"
    assert verdicts["matched_random_gene_sets"] == "not_run"  # no genome index registered in this test
    assert verdicts["sex_confounding"] == "not_run" and verdicts["independent_replication"] == "not_run"
    assert len(report["preregistration_sha256"]) == 64 and report["tests"][0]["prediction"]

    url = f"/api/v1/causal/falsification/{report['result_id']}/tests/label_permutation_accuracy/evidence"
    first = client.post(url, json={}, headers=auth("alice"))
    assert first.status_code == 201, first.text
    assert first.json()["relation"] == "supports" and first.json()["linked"] and first.json()["claim"]["maturity"] == "E0"
    again = client.post(url, json={}, headers=auth("alice")).json()
    assert again["linked"] is False and again["claim"]["id"] == first.json()["claim"]["id"]  # no duplicates
    blocked = client.post(f"/api/v1/causal/falsification/{report['result_id']}/tests/sex_confounding/evidence", json={}, headers=auth("alice"))
    assert blocked.status_code == 409
    assert len(client.get("/api/v1/causal/tests", headers=auth("alice")).json()["items"]) == 6


def test_default_roots_do_not_depend_on_the_working_directory(tmp_path, monkeypatch):
    from genesis_x_core.paths import PROJECT_ROOT, root, sqlite_url
    from genesis_x_provenance import resolve_uri

    for name in ("DATA", "ARTIFACTS", "RESULTS"):
        monkeypatch.delenv(f"GENESIS_{name}_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)  # starting the API from another folder must not change anything
    assert root("results") == PROJECT_ROOT / "var" / "results"
    assert resolve_uri("results://run_x/report.json") == PROJECT_ROOT / "var" / "results" / "run_x" / "report.json"
    assert sqlite_url("sqlite:///var/genesis_x.db") == f"sqlite:///{PROJECT_ROOT / 'var' / 'genesis_x.db'}"
    assert sqlite_url("sqlite:////abs/x.db") == "sqlite:////abs/x.db" and sqlite_url("sqlite://") == "sqlite://"
    monkeypatch.setenv("GENESIS_RESULTS_ROOT", str(tmp_path / "elsewhere"))
    assert root("results") == tmp_path / "elsewhere"
