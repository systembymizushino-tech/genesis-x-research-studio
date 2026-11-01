"""Example: register a SYNTHETIC single-cell dataset and run dataset quality control on it.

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
    print(f"QC of the synthetic dataset: {report['status']}")
    for warning in report["warnings"]:
        print(f"  warning: {warning}")
    return report


if __name__ == "__main__":
    main()
