# Quantum computing and advanced computation (Domain I)

- Status: **partially implemented**
- API namespace: `/api/v1/quantum`
- Additional module: Quantum Advantage Verification Suite (built for molecular ground states)
- Dashboard: `/quantum`, the quantum bench

## Purpose

Claims of quantum advantage need a classical answer to beat and a way to check the quantum one. The suite runs a variational quantum eigensolver (one-step UCCSD) for small molecules on an exact, noiseless simulation, and sets it against Hartree-Fock, MP2, CCSD, CCSD(T) and exact full configuration interaction from PySCF. Each benchmark records qubits, parameters, a CNOT estimate and the shots a real device would need, and an explicit verdict.

## How the simulation works

A UCCSD circuit conserves electron number and spin, so its state stays in the sector of Slater determinants with the molecule's electron counts. The suite builds the Hamiltonian there from the PySCF molecular-orbital integrals (antisymmetrised spin-orbital integrals, Jordan-Wigner sign convention) and applies each excitation exactly with exp(θG) = 1 + sin θ G + (1 − cos θ) G². Gradients come from an adjoint sweep, so cost does not grow with the parameter count. Water in STO-3G is 14 qubits (16,384 states) but 441 determinants.

Checks (unit tests): the sector Hamiltonian's lowest eigenvalue equals PySCF's full CI energy; the Hartree-Fock determinant's diagonal element equals the RHF energy; the adjoint gradient matches finite differences; H2 at 0.74 Å gives the textbook −1.13728 Ha.

## Results on this platform

On H2, HeH+, H4, LiH and H2O the simulated VQE is within 0.1 mHa of exact (chemical accuracy is 1.6 mHa). Stretching H4 to 2.5 Å, CCSD(T) is off by 35 mHa while the VQE stays within 3.5 mHa. Every benchmark is still solved exactly by a classical computer in milliseconds, so every verdict is "no quantum advantage".

## Run it

```bash
pip install pyscf==2.14.0                  # the quantum extra
genesis-x run quantum.advantage_verification   # about 5 seconds
```

`GET /quantum/compute?molecule=H2&r=1.4` computes one benchmark on demand (the dashboard's bond-length control).

## Limits

No quantum hardware; noiseless simulation; minimal basis; CNOT and shot counts are estimates (Jordan-Wigner without optimisation; 1-norm bound without measurement grouping). Planned: noise models, larger active spaces, QM9-based screening and hardware back ends through the compute broker if one becomes available.
