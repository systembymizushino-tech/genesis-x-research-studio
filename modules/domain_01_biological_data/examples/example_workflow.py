"""Example: register a SYNTHETIC single-cell dataset, run dataset quality control and the single-cell audit on it.

    python modules/domain_01_biological_data/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_01_biological_data.synthetic import write_h5ad

    with Sandbox() as box:
        version = box.register("synthetic_liver_example", write_h5ad(box.data / "synthetic-liver.h5ad"))
        run = box.run("data.dataset_qc", {"dataset_version_id": version})
        report = box.result(run["id"], "qc-report.json")
        audit = box.result(box.run("data.single_cell_audit", {"dataset_version_id": version},
                                   {"n_variable_genes": 50, "n_pcs": 10, "k_neighbours": 10, "min_cells_per_cell_type": 20})["id"], "audit-report.json")
    print(f"QC of the synthetic dataset: {report['status']}")
    for warning in report["warnings"]:
        print(f"  warning: {warning}")
    print(f"Audit: {audit['cell_qc']['flagged']['any']} cells flagged; {audit['doublets']['donors_scored']} donors scored for doublets "
          f"(each has {audit['n_cells'] // 9} cells, fewer than the {audit['doublets']['min_cells_per_donor']} needed)")
    for line in audit["batch"]["conclusions"][:3]:
        print(f"  {line}")
    return report


if __name__ == "__main__":
    main()
