"""Domain 25: conformal sets keep their coverage and state their limits; horizon criteria score only what records show."""
import copy
import math

import numpy as np
import pytest

from genesis_x_validation.conformal import conformal_quantile, coverage_interval, cross_conformal_loo, min_calibration_size, prediction_set, score, split_conformal
from modules.domain_25_frontier_research.horizon import evaluate_entry, load_register, review
from tests.support import auth, register_synthetic, run_workflow


def test_finite_sample_threshold_rule():
    assert min_calibration_size(0.1) == 9 and min_calibration_size(0.2) == 4 and min_calibration_size(0.05) == 19
    q = conformal_quantile(np.arange(8) / 10, 0.1)
    assert not q["finite"] and q["threshold"] == math.inf and q["rank"] == 9  # 8 scores are one short at alpha = 0.10
    q = conformal_quantile(np.arange(9) / 10, 0.1)
    assert q["finite"] and q["rank"] == 9 and q["threshold"] == pytest.approx(0.8)
    with pytest.raises(ValueError):
        conformal_quantile([0.1], 1.0)


def test_scores_and_sets():
    p = np.array([0.6, 0.3, 0.1])
    assert score(p, 0, "lac") == pytest.approx(0.4) and score(p, 2, "lac") == pytest.approx(0.9)
    assert score(p, 1, "aps") == pytest.approx(0.9) and score(p, 0, "aps") == pytest.approx(0.6)
    assert prediction_set(p, ["a", "b", "c"], 0.75, "lac") == ["a", "b"]
    assert prediction_set(p, ["a", "b", "c"], math.inf, "lac") == ["a", "b", "c"]


@pytest.mark.parametrize("kind", ["lac", "aps"])
def test_split_conformal_keeps_its_marginal_coverage(kind):
    rng = np.random.default_rng(0)
    classes = ["a", "b", "c"]
    covered, total, sizes = 0, 0, []
    for _ in range(300):
        def draw(n):
            y = rng.integers(0, 3, n)
            logits = rng.normal(0, 1, (n, 3))
            logits[np.arange(n), y] += 1.2  # an informative but imperfect model
            p = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)
            return p, [classes[i] for i in y]
        cp, cy = draw(30)
        tp, ty = draw(20)
        out = split_conformal(cp, cy, tp, classes, alpha=0.2, kind=kind)
        covered += sum(t in s for t, s in zip(ty, out["sets"], strict=True))
        total += len(ty)
        sizes += [len(s) for s in out["sets"]]
    assert covered / total >= 0.8 - 0.01  # the guarantee is >= 1 - alpha on average
    assert covered / total <= 0.8 + 1 / 31 + 0.02  # and not much above it (upper bound 1 - alpha + 1/(n + 1))
    assert 1 < np.mean(sizes) < 3  # informative sets


def test_an_empty_set_is_reported_as_a_miss_not_padded():
    p = np.array([[0.98, 0.01, 0.01]] * 4 + [[0.4, 0.3, 0.3]])
    out = cross_conformal_loo(p, ["a", "a", "a", "a", "a"], ["a", "b", "c"], alpha=0.2)
    last = out["items"][-1]
    assert last["finite"] and last["set"] == [] and not last["covered"] and out["empty_sets"] == 1  # 0.6 exceeds the others' threshold of 0.02


def test_cross_conformal_with_too_few_items_gives_full_sets_and_says_so():
    rng = np.random.default_rng(1)
    p = rng.dirichlet([1, 1, 1], 9)
    labels = ["a", "b", "c"] * 3
    out = cross_conformal_loo(p, labels, ["a", "b", "c"], alpha=0.1, ids=[f"d{i}" for i in range(9)])
    assert out["all_thresholds_infinite"] and out["informative_sets"] == 0 and out["empty_sets"] == 0 and out["mean_set_size"] == 3 and out["empirical_coverage"] == 1
    assert out["minimum_n_for_finite_threshold"] == 9 and out["calibration_n_per_item"] == 8
    lo, hi = coverage_interval(out["covered"], out["n"])
    assert hi == 1.0 and lo < 0.7  # nine items cannot pin coverage down


REG = {"id": "x", "title": "X", "field": "f", "domains": [9], "status": "proposed", "question": "q?",
       "advance_when": [{"kind": "quantum_advantage_found", "text": "a"}], "kill_when": [{"kind": "quantum_no_advantage", "text": "k"}]}


def test_horizon_criteria_score_only_what_records_show():
    assert evaluate_entry(REG, {})["advance"][0]["status"] == "no_source"
    r = evaluate_entry(REG, {"quantum": {"result_id": "res_q", "advantage_found": 0, "benchmarks": 5, "max_qubits": 14}})
    assert r["kill"][0]["status"] == "triggered" and r["review_flag"] == "kill_criteria_triggered" and r["status"] == "proposed"  # flagged, not changed
    r = evaluate_entry(REG, {"quantum": {"result_id": "res_q", "advantage_found": 1, "benchmarks": 5, "max_qubits": 14}})
    assert r["advance"][0]["status"] == "met" and r["review_flag"] == "advance_criteria_met"
    manual = copy.deepcopy(REG) | {"kill_when": [{"kind": "quantum_no_advantage", "text": "k"}, {"kind": "manual", "text": "m"}]}
    r = evaluate_entry(manual, {"quantum": {"result_id": "res_q", "advantage_found": 0, "benchmarks": 5, "max_qubits": 14}})
    assert r["kill"][1]["status"] == "needs_person" and r["review_flag"] is None  # a manual kill criterion blocks an automatic flag


def test_the_register_loads_and_every_entry_has_both_kinds_of_criteria():
    entries = load_register()
    assert len(entries) >= 7 and all(e["advance_when"] and e["kill_when"] for e in entries)
    facts = {"modules": {12: "planned", 10: "planned"}, "campaigns": [], "agex_donors": 9,
             "falsification": {"result_id": "res_f", "tests": [{"id": "label_permutation_accuracy", "verdict": "survived", "p_value": 0.01},
                                                             {"id": "label_permutation_stability", "verdict": "falsified", "p_value": 0.53},
                                                             {"id": "independent_replication", "verdict": "not_run", "p_value": None}]}}
    out = review(entries, facts)
    rows = {e["id"]: e for e in out["entries"]}
    assert rows["single_cell_ageing_clock"]["kill_triggered"] == 1 and rows["single_cell_ageing_clock"]["review_flag"] is None  # 1 of 2 kill criteria
    assert rows["conformal_donor_level"]["advance"][0]["status"] == "not_met" and "needs at least 10" in rows["conformal_donor_level"]["advance"][0]["summary"]
    assert rows["ai_scientist_debate"]["advance"][0]["status"] == "no_source"
    assert all(c["status"] == "needs_person" for c in rows["organoid_ageing_models"]["advance"] + rows["organoid_ageing_models"]["kill"])


def test_workflows_and_api_on_synthetic_data(client, h5ad_path):
    assert client.get("/api/v1/frontier/conformal", headers=auth("alice")).json()["available"] is False
    assert client.get("/api/v1/frontier/conformal/calibration-size", params={"alpha": 0.1}, headers=auth("alice")).json()["minimum_items_with_one_held_out"] == 10
    version = register_synthetic(client, h5ad_path)
    run = run_workflow(client, "frontier.conformal_agex", {"dataset_version_id": version}, {"max_features": 6, "cell_type": "hepatocyte"})
    rep = client.get("/api/v1/frontier/conformal", headers=auth("alice")).json()
    assert rep["available"] and rep["run_id"] == run["id"] and rep["n_donors"] == 9
    assert rep["finite_threshold_alphas"] == [0.2, 0.3] and rep["minimum_donors_needed"]["0.1"] == 10
    assert all(it["size"] == len(rep["classes"]) for r in rep["runs"] if r["alpha"] == 0.1 for it in r["items"])
    live = client.get("/api/v1/frontier/horizon", headers=auth("alice")).json()
    assert live["n_entries"] >= 7
    conf = client.get("/api/v1/frontier/horizon/conformal_donor_level", headers=auth("alice")).json()
    assert conf["advance"][0]["evidence"] == [rep["result_id"]]
    assert client.get("/api/v1/frontier/horizon/nope", headers=auth("alice")).status_code == 404
    run_workflow(client, "frontier.horizon_review", {})
