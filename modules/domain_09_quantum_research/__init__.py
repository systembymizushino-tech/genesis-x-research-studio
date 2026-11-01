"""Quantum computing and advanced computation (Domain I) - status: partially implemented.

Current scope: the Quantum Advantage Verification Suite for molecular electronic structure.
Classical baselines (Hartree-Fock, MP2, CCSD, CCSD(T), exact full CI) come from PySCF; the
variational quantum eigensolver (UCCSD ansatz) runs on an exact, noiseless state-vector
simulation in the molecule's fixed-electron-number sector, and quantum resources (qubits,
parameters, CNOT estimates, shots for chemical accuracy) are estimated. Every benchmark gets an
explicit advantage verdict. No quantum hardware is used or claimed.
"""

MODULE_ID = "I"
STATUS = "partially_implemented"

LIMITATIONS = [
    "No quantum hardware: the VQE runs on an exact, noiseless state-vector simulation, which a real device would only approximate.",
    "Molecules are small (minimal STO-3G basis) so that exact classical answers exist to check against; at this size classical methods are always faster.",
    "CNOT counts are Jordan-Wigner estimates without circuit optimisation; shot counts use the Hamiltonian 1-norm and ignore measurement grouping.",
    "A quantum advantage needs a problem beyond exact classical reach where the quantum answer can still be verified; none of these benchmarks is such a problem.",
]

CHEMICAL_ACCURACY = 1.6e-3  # hartree (1 kcal/mol)
