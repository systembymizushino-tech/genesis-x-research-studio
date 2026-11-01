"""Domain H: the Experiment Value Calculator arithmetic and closed-loop conclusion of an experiment."""
import pytest

from modules.experimental_science import value as V


def test_power_and_sample_size_match_textbook_values():
    # d = 0.8 needs 26 per group for 80% power at alpha 0.05 (Cohen 1988).
    assert V.required_n(0.8) == 26
    assert V.power_two_sample(0.8, 26) == pytest.approx(0.807, abs=0.01)
    assert V.required_n(0.0) is None and V.power_two_sample(1.0, 1) == 0.0
    assert V.power_binomial(0.78, 0.33, 12) > V.power_binomial(0.5, 0.33, 12)


def test_information_follows_bayes_rule():
    info = V.information(0.5, 0.8, 0.05)
    assert info["posterior_if_positive"] == pytest.approx(0.4 / 0.425)
    assert info["posterior_if_negative"] == pytest.approx(0.1 / 0.575)
    assert 0 < info["expected_bits"] < 1
    assert V.information(0.5, 0.05, 0.05)["expected_bits"] == pytest.approx(0.0, abs=1e-12)  # a test no better than chance teaches nothing
    assert V.information(0.5, 0.99, 0.05)["expected_bits"] > info["expected_bits"]
    ev = V.evaluate(prior=0.5, power=0.8, alpha=0.05, cost=200, weeks=4)
    assert ev["bits_per_100_cost"] == pytest.approx(0.5 * info["expected_bits"])


def test_planning_effect_is_conservative():
    # A huge effect on 4 against 2 donors still has a wide interval; the plan is capped.
    assert 0 < V.effect_lower_bound(41.0, 4, 2) < 41.0
    assert V.planning_effect(41.0, 4, 2, {"confidence": 0.9, "max_effect_size_d": 2.0}) == 2.0
    # An effect the donors cannot distinguish from zero plans as zero, so no sample size reaches 80% power.
    assert V.effect_lower_bound(1.0, 4, 2) == 0.0 and V.required_n(0.0) is None
    # With many donors the bound approaches the estimate.
    assert V.effect_lower_bound(1.0, 200, 200) == pytest.approx(1.0, abs=0.2)
    assert V.effect_lower_bound(-3.0, 10, 10) == V.effect_lower_bound(3.0, 10, 10)


def test_costs_file_loads():
    costs = V.load_costs()
    assert costs["items"]["qpcr_sample"] == 1 and "qpcr_age_comparison" in costs["designs"]


def test_closed_loop_conclusion_updates_belief(factory):
    from genesis_x_core.contracts import Role
    from genesis_x_core.storage.db import session_scope
    from genesis_x_governance.permissions import Principal
    from modules.experimental_science import closed_loop as L

    alice = Principal("alice", Role.RESEARCHER)
    candidate = {"id": "qpcr-Cyp2e1", "kind": "qpcr_age_comparison", "gene": "Cyp2e1", "title": "Measure Cyp2e1 in liver of young and old mice by qPCR",
                 "claim": "Cyp2e1 expression in hepatocytes differs between young and old mice.", "design": "4 young and 4 old mice", "alpha": 0.05,
                 "power": 0.8, "prior": 0.35, "prior_reason": "test", "animals_per_group": 4, "expected_bits": 0.3}
    with session_scope(factory) as s:
        e = L.experiment_from_candidate(s, alice, candidate, ranking_result_id="result_x")
        rows = [{"measurement": "delta_ct", "value": v, "conditions": {"group": g, "animal": f"{g}{i}"}, "replicate": r}
                for g, base in (("young", 5.0), ("old", 8.0)) for i in range(4) for r, v in enumerate((base + 0.1 * i, base + 0.1 * i + 0.05))]
        rows.append({"measurement": "delta_ct", "value": float("nan"), "conditions": {"group": "old", "animal": "old9"}})
        obs = L.record_observations(s, alice, e.id, rows)
        assert sum(o.quality_status == "passed" for o in obs) == 16
        out = L.conclude(s, alice, e.id)
        assert out["analysis"]["outcome"] == "positive" and out["relation"] == "supports"
        assert out["posterior"] == pytest.approx(V.information(0.35, 0.8)["posterior_if_positive"])
        assert out["analysis"]["groups"]["old"]["n"] == 4  # replicates averaged per animal; the NaN row is excluded
        assert out["analysis"]["comparison"] == "old against young" and out["analysis"]["effect_size_d"] > 0  # registered order, not alphabetical
        assert out["analysis"]["statistic"] > 0 and out["analysis"]["direction_observed"] == "higher in old"
        assert L.conclude(s, alice, e.id) == out  # idempotent
        with pytest.raises(Exception):
            L.record_observations(s, alice, e.id, rows)


def _run(client, workflow_id, inputs, parameters):
    from tests.conftest import auth

    r = client.post("/api/v1/workflows/runs", json={"workflow_id": workflow_id, "inputs": inputs, "parameters": parameters}, headers=auth("alice"))
    assert r.status_code == 202, r.text
    run = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth("alice")).json()
    assert run["state"] == "succeeded", run.get("error")
    return run


def test_value_ranking_plan_observe_conclude_and_rerank(client, roots, h5ad_path):
    from tests.conftest import auth

    h = auth("alice")
    d = client.post("/api/v1/datasets", json={"name": "synthetic_liver", "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=h).json()
    v = client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(h5ad_path)}, headers=h).json()
    assert client.get("/api/v1/experiments/value", headers=h).json()["available"] is False
    _run(client, "aging.gene_stability_audit", {"dataset_version_id": v["id"]}, {"max_features": 6})
    params = {"young_label": "3 month-old stage", "old_label": "24 month-old stage", "top_genes": 4}
    _run(client, "experiments.value_ranking", {"dataset_version_id": v["id"]}, params)

    ranking = client.get("/api/v1/experiments/value", headers=h).json()
    cands = ranking["candidates"]
    assert ranking["available"] and cands and [c["rank"] for c in cands] == list(range(1, len(cands) + 1))
    assert all(c["kind"] == "qpcr_age_comparison" and c["prior"] == 0.5 for c in cands)  # no falsification report: no prior evidence either way
    assert cands[0]["bits_per_100_cost"] >= cands[-1]["bits_per_100_cost"]
    top = cands[0]

    ev = client.post("/api/v1/experiments/value/evaluate", json={"prior": 0.5, "cost": 100, "effect_size_d": 0.8, "n_per_group": 26}, headers=h).json()
    assert ev["n_for_80_percent_power"] == 26 and 0.79 < ev["power"] < 0.82
    assert client.post("/api/v1/experiments/value/evaluate", json={"prior": 0.5, "cost": 100}, headers=h).status_code == 422
    assert client.post("/api/v1/experiments/value/candidates/nope/plan", json={}, headers=h).status_code == 404
    assert client.post(f"/api/v1/experiments/value/candidates/{top['id']}/plan", json={}, headers=auth("bob")).status_code == 403  # reviewers do not plan experiments

    planned = client.post(f"/api/v1/experiments/value/candidates/{top['id']}/plan", json={}, headers=h)
    assert planned.status_code == 201, planned.text
    exp = planned.json()
    assert exp["status"] == "planned" and exp["design"]["candidate_id"] == top["id"] and exp["design"]["prior"] == 0.5
    young_mean = 5.0 if top["effect_size_d"] > 0 else 8.0  # measurements follow the direction the registered data predicted
    rows = [{"measurement": "log2 relative expression", "value": (young_mean if g == "young" else 13.0 - young_mean) + 0.2 * i + 0.05 * r,
             "conditions": {"group": g, "animal": f"{g}{i}"}, "replicate": r} for g in ("young", "old") for i in range(4) for r in range(3)]
    added = client.post(f"/api/v1/experiments/{exp['id']}/observations", json={"items": rows}, headers=h).json()
    assert added == {"recorded": 24, "failed_quality": 0}
    detail = client.get(f"/api/v1/experiments/{exp['id']}", headers=h).json()
    assert detail["status"] == "running" and len(detail["observations"]) == 24

    out = client.post(f"/api/v1/experiments/{exp['id']}/conclude", json={}, headers=h).json()
    assert out["analysis"]["outcome"] == "positive" and out["relation"] == "supports" and out["posterior"] > 0.5
    assert out["analysis"]["direction_matches"] is True  # the data predicted this direction; the measurements agree
    assert out["claim"]["maturity"] == "E0"  # the evidence is linked; promotion stays a reviewer's decision
    claim = client.get(f"/api/v1/evidence/claims/{out['claim_id']}", headers=h).json()
    assert [e["source"]["source_type"] for e in claim["evidence"]] == ["experimental_observation"]
    assert claim["assessment"]["max_supported"] == "E1"  # stages are cumulative: E3 also needs E2 (two independent sources)
    assert client.post(f"/api/v1/experiments/{exp['id']}/observations", json={"items": rows[:1]}, headers=h).status_code == 409

    _run(client, "experiments.value_ranking", {"dataset_version_id": v["id"]}, params)
    again = {c["id"]: c for c in client.get("/api/v1/experiments/value", headers=h).json()["candidates"]}
    assert again[top["id"]]["prior"] == pytest.approx(out["posterior"]) and again[top["id"]]["tested_in"] == exp["id"]
    assert again[top["id"]]["expected_bits"] < top["expected_bits"]  # a belief already moved toward certainty has less left to learn
