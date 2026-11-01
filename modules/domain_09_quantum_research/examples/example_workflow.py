"""Example: the hydrogen molecule, simulated VQE against Hartree-Fock, CCSD(T) and the exact answer.

    python modules/domain_09_quantum_research/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox

    with Sandbox() as box:
        run = box.run("quantum.advantage_verification", {}, {"molecules": "H2", "curves": "H2:0.74,1.5"})
        report = box.result(run["id"], "quantum-report.json")
    b = report["benchmarks"][0]
    print(f"{b['title']} at {b['bond_length']} A on {b['qubits']} qubits:")
    for method, error in b["errors_vs_fci"].items():
        print(f"  {method}: {error * 1000:+.3f} mHa from exact")
    print(f"  VQE (simulated): {b['vqe']['error_vs_fci'] * 1000:+.4f} mHa from exact")
    print(f"Verdict: {b['verdict']['summary']}")
    return report


if __name__ == "__main__":
    main()
