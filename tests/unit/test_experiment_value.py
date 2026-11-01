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
        assert L.conclude(s, alice, e.id) == out  # idempotent
        with pytest.raises(Exception):
            L.record_observations(s, alice, e.id, rows)
