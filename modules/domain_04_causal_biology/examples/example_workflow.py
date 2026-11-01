"""Example: run the Scientific Falsification Engine on SYNTHETIC data with a planted signal.

Small settings keep it quick; the real run enumerates every label assignment.

    python modules/domain_04_causal_biology/examples/example_workflow.py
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
        run = box.run("causal.falsification_battery", {"dataset_version_id": version},
                      {"max_features": 6, "max_exact": 0, "n_random": 39, "n_gene_sets": 9, "n_jobs": 1, "cell_type": "hepatocyte"})
        report = box.result(run["id"], "falsification-report.json")
    print(f"Pre-registration {report['preregistration_sha256'][:16]}..., observed accuracy {report['observed_accuracy']:.2f}")
    for test in report["tests"]:
        p = "" if test["p_value"] is None else f" (p = {test['p_value']:.3f})"
        print(f"  {test['title']}: {test['verdict']}{p}")
    return report


if __name__ == "__main__":
    main()
