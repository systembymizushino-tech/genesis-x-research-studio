"""Domain I: the simulated VQE against exact classical answers, and the advantage verdicts."""
import numpy as np
import pytest

pytest.importorskip("pyscf")

from modules.domain_09_quantum_research import CHEMICAL_ACCURACY  # noqa: E402
from modules.domain_09_quantum_research import chemistry as Q  # noqa: E402
from tests.support import assert_result_schemas, auth  # noqa: E402


@pytest.mark.parametrize("name", ["H2", "LiH"])
def test_sector_hamiltonian_reproduces_full_ci(name):
    c = Q.classical(name)
    sector = Q.Sector(c.n_spatial, c.n_alpha, c.n_beta)
    H, norm = Q.hamiltonian(sector, c.h1, c.eri, c.e_nuc)
    assert np.allclose(H.toarray(), H.toarray().T)
    assert np.linalg.eigvalsh(H.toarray())[0] == pytest.approx(c.energies["fci"], abs=1e-8)
    # The Hartree-Fock determinant's energy is the RHF energy.
    i = sector.index[sector.hf]
    assert H[i, i] == pytest.approx(c.energies["hartree_fock"], abs=1e-8)
    assert norm > abs(c.energies["fci"])


def test_known_reference_value_for_hydrogen():
    b = Q.benchmark("H2", 0.74)
    assert b["classical"]["fci"]["energy"] == pytest.approx(-1.13728, abs=2e-5)  # STO-3G H2 at 0.74 Å
    assert b["qubits"] == 4 and b["sector_dimension"] == 4 and b["vqe"]["chemically_accurate"]


def test_adjoint_gradient_matches_finite_differences():
    c = Q.classical("H4")
    sector = Q.Sector(c.n_spatial, c.n_alpha, c.n_beta)
    H, _ = Q.hamiltonian(sector, c.h1, c.eri, c.e_nuc)
    ex = Q.uccsd_excitations(sector)
    psi0 = np.zeros(sector.dim)
    psi0[sector.index[sector.hf]] = 1.0
    theta = np.random.default_rng(0).normal(0, 0.1, len(ex))
    _, grad, _ = Q.energy_and_gradient(theta, H, ex, psi0)
    eps = 1e-6
    for k in (0, 5, len(ex) - 1):
        up, down = theta.copy(), theta.copy()
        up[k] += eps
        down[k] -= eps
        fd = (Q.energy_and_gradient(up, H, ex, psi0)[0] - Q.energy_and_gradient(down, H, ex, psi0)[0]) / (2 * eps)
        assert grad[k] == pytest.approx(fd, abs=1e-6)


def test_vqe_and_verdict_on_a_strongly_correlated_chain():
    b = Q.benchmark("H4", 1.0)
    assert abs(b["vqe"]["error_vs_fci"]) < CHEMICAL_ACCURACY
    assert b["errors_vs_fci"]["hartree_fock"] > 0.05  # mean field misses correlation badly
    assert b["verdict"]["status"] == "no_advantage" and "Exact classical answer" in b["verdict"]["reasons"]
    top = b["vqe"]["state"]  # the eight most probable determinants
    assert top[0]["determinant"] == "2200" and 0.9 < sum(s["probability"] for s in top) <= 1.0 + 1e-9
    noise = Q.shot_noise(b["one_norm"], [100, 10_000])
    assert noise[0]["standard_error"] == pytest.approx(10 * noise[1]["standard_error"])


def test_quantum_api_and_workflow(client):
    on_demand = client.get("/api/v1/quantum/compute?molecule=H2&r=1.5", headers=auth("alice")).json()
    assert on_demand["bond_length"] == 1.5 and on_demand["vqe"]["chemically_accurate"]
    assert client.get("/api/v1/quantum/compute?molecule=XeF6", headers=auth("alice")).status_code == 422
    assert client.get("/api/v1/quantum/report", headers=auth("alice")).json()["available"] is False
    r = client.post("/api/v1/workflows/runs", json={"workflow_id": "quantum.advantage_verification", "inputs": {}, "parameters": {"molecules": "H2,HeH+", "curves": "H2:0.74,2.0"}},
                    headers=auth("alice"))
    run = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth("alice")).json()
    assert run["state"] == "succeeded", run.get("error")
    assert assert_result_schemas(client, run["id"]) == 1  # quantum-report.json matches schemas.QuantumReport
    report = client.get("/api/v1/quantum/report", headers=auth("alice")).json()
    assert report["summary"]["advantage_found"] == 0 and len(report["benchmarks"]) == 2
    assert [p["r"] for p in report["curves"][0]["points"]] == [0.74, 2.0]
