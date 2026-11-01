"""Electronic structure benchmarks: classical baselines (PySCF) and a simulated VQE.

The VQE state lives in the molecule's sector of fixed electron number and spin projection, in a
basis of Slater determinants (bit strings over spin orbitals, alpha and beta interleaved). That
sector is exactly the part of the 2^n-dimensional qubit space a number- and spin-conserving
circuit such as UCCSD can reach, so simulating there is exact and small (441 states for water in
STO-3G instead of 16,384). Fermionic signs follow the Jordan-Wigner convention: an operator on
spin orbital k picks up (-1) for every occupied spin orbital below k.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from itertools import combinations
from typing import Any

import numpy as np
from scipy import sparse

from genesis_x_core.errors import ReadinessError
from modules.domain_09_quantum_research import CHEMICAL_ACCURACY

ANGSTROM = "Angstrom"

MOLECULES: dict[str, dict[str, Any]] = {
    "H2": {"title": "Hydrogen", "atoms": lambda r=0.74: [("H", (0, 0, 0)), ("H", (0, 0, r))], "charge": 0, "default_r": 0.74},
    "HeH+": {"title": "Helium hydride cation", "atoms": lambda r=0.772: [("He", (0, 0, 0)), ("H", (0, 0, r))], "charge": 1, "default_r": 0.772},
    "LiH": {"title": "Lithium hydride", "atoms": lambda r=1.6: [("Li", (0, 0, 0)), ("H", (0, 0, r))], "charge": 0, "default_r": 1.6},
    "H4": {"title": "Linear H4 chain (strongly correlated)", "atoms": lambda r=1.0: [("H", (0, 0, i * r)) for i in range(4)], "charge": 0, "default_r": 1.0},
    "H2O": {"title": "Water", "atoms": lambda r=0.9572: _water(r), "charge": 0, "default_r": 0.9572},
}


def _water(r: float) -> list[tuple[str, tuple[float, float, float]]]:
    angle = np.deg2rad(104.52) / 2
    return [("O", (0.0, 0.0, 0.0)), ("H", (0.0, r * np.sin(angle), r * np.cos(angle))), ("H", (0.0, -r * np.sin(angle), r * np.cos(angle)))]


def _pyscf():
    try:
        import pyscf  # noqa: F401
        from pyscf import ao2mo, cc, fci, gto, mp, scf
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise ReadinessError("PySCF is not installed. Install the quantum extra: pip install 'pyscf==2.14.0'") from exc
    return gto, scf, mp, cc, fci, ao2mo


# ------------------------------------------------------------------ classical baselines


@dataclass
class Classical:
    name: str
    atoms: list[tuple[str, tuple[float, float, float]]]
    n_spatial: int
    n_alpha: int
    n_beta: int
    e_nuc: float
    h1: np.ndarray  # MO basis one-electron integrals
    eri: np.ndarray  # MO basis two-electron integrals, chemist notation (pq|rs)
    energies: dict[str, float]
    seconds: dict[str, float]


def classical(name: str, r: float | None = None, basis: str = "sto-3g") -> Classical:
    gto, scf, mp, cc, fci, ao2mo = _pyscf()
    spec = MOLECULES[name]
    atoms = spec["atoms"](r if r is not None else spec["default_r"])
    mol = gto.M(atom=[(el, xyz) for el, xyz in atoms], basis=basis, charge=spec["charge"], spin=0, unit=ANGSTROM, verbose=0)
    seconds: dict[str, float] = {}
    energies: dict[str, float] = {}

    t = time.perf_counter()
    mf = scf.RHF(mol)
    mf.conv_tol = 1e-11
    energies["hartree_fock"] = float(mf.kernel())
    seconds["hartree_fock"] = time.perf_counter() - t

    t = time.perf_counter()
    energies["mp2"] = float(mp.MP2(mf).run().e_tot)
    seconds["mp2"] = time.perf_counter() - t

    t = time.perf_counter()
    ccsd = cc.CCSD(mf).run()
    energies["ccsd"] = float(ccsd.e_tot)
    seconds["ccsd"] = time.perf_counter() - t
    t = time.perf_counter()
    energies["ccsd_t"] = float(ccsd.e_tot + ccsd.ccsd_t()) if mol.nelectron > 2 else float(ccsd.e_tot)
    seconds["ccsd_t"] = time.perf_counter() - t + seconds["ccsd"]

    t = time.perf_counter()
    energies["fci"] = float(fci.FCI(mf).kernel()[0])
    seconds["fci"] = time.perf_counter() - t

    c = mf.mo_coeff
    n = c.shape[1]
    h1 = c.T @ mf.get_hcore() @ c
    eri = ao2mo.restore(1, ao2mo.kernel(mol, c), n)
    na, nb = mol.nelec
    return Classical(name, atoms, n, int(na), int(nb), float(mol.energy_nuc()), h1, eri, energies, seconds)


# ------------------------------------------------------------------ the fixed-particle sector


def _occupied(det: int, n: int) -> list[int]:
    return [k for k in range(n) if det >> k & 1]


def _apply(det: int, annihilate: tuple[int, ...], create: tuple[int, ...]) -> tuple[int, int] | None:
    """Apply a_r ... then a†_p ... (rightmost first); return (new det, sign) or None if it vanishes."""
    sign = 1
    for k in annihilate:
        if not det >> k & 1:
            return None
        if bin(det & ((1 << k) - 1)).count("1") % 2:
            sign = -sign
        det ^= 1 << k
    for k in create:
        if det >> k & 1:
            return None
        if bin(det & ((1 << k) - 1)).count("1") % 2:
            sign = -sign
        det |= 1 << k
    return det, sign


class Sector:
    """Determinants with fixed numbers of alpha and beta electrons; spin orbital 2k is alpha, 2k+1 beta."""

    def __init__(self, n_spatial: int, n_alpha: int, n_beta: int):
        self.n_spatial, self.n_alpha, self.n_beta = n_spatial, n_alpha, n_beta
        self.n_spin = 2 * n_spatial
        dets = []
        for alpha in combinations(range(n_spatial), n_alpha):
            for beta in combinations(range(n_spatial), n_beta):
                det = 0
                for k in alpha:
                    det |= 1 << (2 * k)
                for k in beta:
                    det |= 1 << (2 * k + 1)
                dets.append(det)
        self.dets = sorted(dets)
        self.index = {d: i for i, d in enumerate(self.dets)}
        hf = 0
        for k in range(n_alpha):
            hf |= 1 << (2 * k)
        for k in range(n_beta):
            hf |= 1 << (2 * k + 1)
        self.hf = hf

    @property
    def dim(self) -> int:
        return len(self.dets)

    def label(self, det: int) -> str:
        """Occupation string per spatial orbital: 2 doubly occupied, a/b singly, 0 empty."""
        out = []
        for k in range(self.n_spatial):
            a, b = det >> (2 * k) & 1, det >> (2 * k + 1) & 1
            out.append("2" if a and b else "a" if a else "b" if b else "0")
        return "".join(out)


def spin_orbital_integrals(h1: np.ndarray, eri: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One-electron h_PQ and antisymmetrised <PQ||RS> over interleaved spin orbitals."""
    n = h1.shape[0]
    m = 2 * n
    spin = np.arange(m) % 2
    spatial = np.arange(m) // 2
    h = h1[np.ix_(spatial, spatial)] * (spin[:, None] == spin[None, :])
    # physicist <PQ|RS> = (pr|qs) with matching spins P~R and Q~S
    phys = eri[np.ix_(spatial, spatial, spatial, spatial)].transpose(0, 2, 1, 3)
    same = (spin[:, None, None, None] == spin[None, None, :, None]) & (spin[None, :, None, None] == spin[None, None, None, :])
    phys = phys * same
    anti = phys - phys.transpose(0, 1, 3, 2)
    return h, anti


def hamiltonian(sector: Sector, h1: np.ndarray, eri: np.ndarray, e_nuc: float) -> tuple[sparse.csr_matrix, float]:
    """The molecular Hamiltonian in the sector, and the 1-norm of its second-quantised coefficients."""
    h, anti = spin_orbital_integrals(h1, eri)
    m = sector.n_spin
    one = [(p, q, h[p, q]) for p in range(m) for q in range(m) if abs(h[p, q]) > 1e-12]
    two: dict[tuple[int, int], list[tuple[int, int, float]]] = {}
    norm = sum(abs(v) for _, _, v in one)
    for r, s in combinations(range(m), 2):
        terms = [(p, q, anti[p, q, r, s]) for p, q in combinations(range(m), 2) if abs(anti[p, q, r, s]) > 1e-12]
        if terms:
            two[(r, s)] = terms
            norm += sum(abs(v) for _, _, v in terms)
    rows, cols, vals = [], [], []
    for j, det in enumerate(sector.dets):
        for p, q, v in one:
            out = _apply(det, (q,), (p,))
            if out:
                rows.append(sector.index[out[0]])
                cols.append(j)
                vals.append(v * out[1])
        occ = _occupied(det, m)
        for r, s in combinations(occ, 2):
            for p, q, v in two.get((r, s), ()):
                # a†_p a†_q a_s a_r acting on |det>: a_r first, then a_s, then a†_q, then a†_p
                out = _apply(det, (r, s), (q, p))
                if out:
                    rows.append(sector.index[out[0]])
                    cols.append(j)
                    vals.append(v * out[1])
    dim = sector.dim
    H = sparse.csr_matrix((vals, (rows, cols)), shape=(dim, dim)) + e_nuc * sparse.identity(dim, format="csr")
    return H, float(norm + abs(e_nuc))


# ------------------------------------------------------------------ UCCSD ansatz and VQE


@dataclass
class Excitation:
    label: str
    occupied: tuple[int, ...]
    virtual: tuple[int, ...]
    generator: sparse.csr_matrix


def uccsd_excitations(sector: Sector) -> list[Excitation]:
    """Spin-conserving single and double excitations from Hartree-Fock, as anti-Hermitian generators T - T†."""
    m = sector.n_spin
    occ = [k for k in range(m) if sector.hf >> k & 1]
    vir = [k for k in range(m) if not sector.hf >> k & 1]
    spin = lambda k: k % 2  # noqa: E731
    excitations: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    for i in occ:
        for a in vir:
            if spin(i) == spin(a):
                excitations.append(((i,), (a,)))
    for i, j in combinations(occ, 2):
        for a, b in combinations(vir, 2):
            if spin(i) + spin(j) == spin(a) + spin(b):
                excitations.append(((i, j), (a, b)))
    out = []
    for o, v in excitations:
        rows, cols, vals = [], [], []
        for col, det in enumerate(sector.dets):
            res = _apply(det, o, tuple(reversed(v)))
            if res:
                rows.append(sector.index[res[0]])
                cols.append(col)
                vals.append(float(res[1]))
        T = sparse.csr_matrix((vals, (rows, cols)), shape=(sector.dim, sector.dim))
        name = ("single " if len(o) == 1 else "double ") + ",".join(map(str, o)) + "→" + ",".join(map(str, v))
        out.append(Excitation(name, o, v, (T - T.T).tocsr()))
    # Doubles first, then singles: a common ordering for one-step UCCSD.
    return sorted(out, key=lambda e: -len(e.occupied))


def _rotate(G: sparse.csr_matrix, theta: float, psi: np.ndarray) -> np.ndarray:
    """exp(theta G) psi, exactly, for an excitation generator (G^3 = -G)."""
    g = G @ psi
    return psi + np.sin(theta) * g + (1 - np.cos(theta)) * (G @ g)


def energy_and_gradient(theta: np.ndarray, H: sparse.csr_matrix, excitations: list[Excitation], psi0: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """Energy of the UCCSD state and its exact gradient (adjoint method: two sweeps whatever the parameter count)."""
    psi = psi0
    for t, ex in zip(theta, excitations, strict=True):
        psi = _rotate(ex.generator, t, psi)
    lam = H @ psi
    energy = float(psi @ lam)
    grad = np.zeros_like(theta)
    for k in range(len(excitations) - 1, -1, -1):
        G = excitations[k].generator
        grad[k] = 2.0 * float(lam @ (G @ psi))
        psi = _rotate(G, -theta[k], psi)
        lam = _rotate(G, -theta[k], lam)
    return energy, grad, psi


def vqe(H: sparse.csr_matrix, sector: Sector, *, max_iterations: int = 400) -> dict[str, Any]:
    from scipy.optimize import minimize

    excitations = uccsd_excitations(sector)
    psi0 = np.zeros(sector.dim)
    psi0[sector.index[sector.hf]] = 1.0
    history: list[float] = []

    def fun(theta: np.ndarray) -> tuple[float, np.ndarray]:
        e, g, _ = energy_and_gradient(theta, H, excitations, psi0)
        history.append(e)
        return e, g

    t = time.perf_counter()
    if excitations:
        result = minimize(fun, np.zeros(len(excitations)), jac=True, method="L-BFGS-B", options={"maxiter": max_iterations, "gtol": 1e-9})
        theta = result.x
    else:
        theta = np.zeros(0)
    energy, _, _ = energy_and_gradient(theta, H, excitations, psi0)
    psi = psi0
    for t_k, ex in zip(theta, excitations, strict=True):
        psi = _rotate(ex.generator, t_k, psi)
    seconds = time.perf_counter() - t
    order = np.argsort(-(psi ** 2))[:8]
    return {
        "energy": energy, "parameters": len(excitations), "evaluations": len(history), "seconds": seconds,
        "history": history[:: max(1, len(history) // 60)] + history[-1:],
        "state": [{"determinant": sector.label(sector.dets[i]), "probability": float(psi[i] ** 2)} for i in order if psi[i] ** 2 > 1e-4],
        "largest_amplitudes": sorted(({"excitation": ex.label, "theta": float(t_k)} for t_k, ex in zip(theta, excitations, strict=True)), key=lambda x: -abs(x["theta"]))[:6],
        "excitations": excitations,
    }


def cnot_estimate(excitations: list[Excitation]) -> int:
    """Jordan-Wigner CNOT estimate for one UCCSD step: ladders across each excitation's span, no optimisation."""
    total = 0
    for ex in excitations:
        span = max(ex.occupied + ex.virtual) - min(ex.occupied + ex.virtual)
        total += 4 * span if len(ex.occupied) == 1 else 16 * span
    return total


# ------------------------------------------------------------------ one benchmark


def benchmark(name: str, r: float | None = None, *, run_vqe: bool = True) -> dict[str, Any]:
    c = classical(name, r)
    sector = Sector(c.n_spatial, c.n_alpha, c.n_beta)
    t = time.perf_counter()
    H, one_norm = hamiltonian(sector, c.h1, c.eri, c.e_nuc)
    build = time.perf_counter() - t
    exact = float(np.linalg.eigvalsh(H.toarray())[0]) if sector.dim <= 2000 else None
    out: dict[str, Any] = {
        "molecule": name, "title": MOLECULES[name]["title"], "bond_length": r if r is not None else MOLECULES[name]["default_r"], "basis": "sto-3g",
        "atoms": [{"element": el, "xyz": list(map(float, xyz))} for el, xyz in c.atoms],
        "electrons": c.n_alpha + c.n_beta, "spatial_orbitals": c.n_spatial, "qubits": 2 * c.n_spatial, "full_qubit_dimension": 2 ** (2 * c.n_spatial),
        "sector_dimension": sector.dim, "classical": {k: {"energy": v, "seconds": c.seconds[k]} for k, v in c.energies.items()},
        "sector_check": {"diagonalised_energy": exact, "matches_fci": exact is not None and abs(exact - c.energies["fci"]) < 1e-7}, "hamiltonian_seconds": build,
        "one_norm": one_norm, "shots_for_chemical_accuracy": int(np.ceil((one_norm / CHEMICAL_ACCURACY) ** 2)),
    }
    fci_e = c.energies["fci"]
    out["errors_vs_fci"] = {k: v - fci_e for k, v in c.energies.items() if k != "fci"}
    if run_vqe:
        v = vqe(H, sector)
        out["vqe"] = {k: val for k, val in v.items() if k != "excitations"} | {
            "error_vs_fci": v["energy"] - fci_e, "chemically_accurate": abs(v["energy"] - fci_e) < CHEMICAL_ACCURACY,
            "cnot_estimate": cnot_estimate(v["excitations"]),
        }
    out["verdict"] = advantage_verdict(out)
    return out


def advantage_verdict(b: dict[str, Any]) -> dict[str, str]:
    """No benchmark here can show an advantage: each is solved exactly by a classical computer. The verdict says so, with the numbers."""
    fci = b["classical"]["fci"]
    reasons = [f"Exact classical answer (full CI) in {fci['seconds'] * 1000:.0f} ms over a {b['sector_dimension']}-determinant space."]
    if "vqe" in b:
        v = b["vqe"]
        reasons.append(
            f"The simulated VQE ({v['parameters']} parameters, about {v['cnot_estimate']:,} CNOTs per circuit) "
            + ("reached chemical accuracy" if v["chemically_accurate"] else f"missed chemical accuracy by {abs(v['error_vs_fci']) * 1000:.2f} mHa")
            + f", and real hardware would need about {b['shots_for_chemical_accuracy']:.1e} shots per energy estimate."
        )
    ccsd_t = b["errors_vs_fci"]["ccsd_t"]
    if abs(ccsd_t) < CHEMICAL_ACCURACY:
        reasons.append("Classical CCSD(T) is already within chemical accuracy.")
    else:
        reasons.append(f"Classical CCSD(T) misses by {abs(ccsd_t) * 1000:.1f} mHa here (strong correlation), but exact classical diagonalisation is still cheap at this size.")
    return {"status": "no_advantage", "summary": "No quantum advantage: a classical computer solves this exactly, faster.", "reasons": " ".join(reasons)}


def dissociation_curve(name: str, lengths: list[float]) -> dict[str, Any]:
    """Energies along a bond stretch: where mean-field methods fail and correlation matters."""
    points = []
    for r in lengths:
        b = benchmark(name, r)
        points.append({"r": r, **{k: v["energy"] for k, v in b["classical"].items()}, "vqe": b["vqe"]["energy"], "vqe_error": b["vqe"]["error_vs_fci"]})
    worst = max(points, key=lambda p: abs(p["vqe_error"]))
    hf_worst = max(points, key=lambda p: abs(p["hartree_fock"] - p["fci"]))
    return {"molecule": name, "points": points,
            "summary": (f"Hartree-Fock is off by up to {abs(hf_worst['hartree_fock'] - hf_worst['fci']) * 1000:.0f} mHa (at {hf_worst['r']} Å); "
                        f"the simulated VQE stays within {abs(worst['vqe_error']) * 1000:.2f} mHa of exact.")}


def shot_noise(one_norm: float, shots: list[int] | None = None) -> list[dict[str, float]]:
    """Standard error of an energy estimate from a finite number of measurements (1-norm bound, no grouping)."""
    return [{"shots": float(n), "standard_error": one_norm / np.sqrt(n)} for n in (shots or [10**k for k in range(3, 11)])]
