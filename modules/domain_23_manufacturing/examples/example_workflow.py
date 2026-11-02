"""Example: score SYNTHETIC candidates against the readiness ladder, in a throwaway sandbox.

    python modules/domain_23_manufacturing/examples/example_workflow.py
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
        box.run("aging.gene_stability_audit", {"dataset_version_id": version}, {"max_features": 6})
        run = box.run("readiness.assess", {})
        report = box.result(run["id"], "readiness-report.json")
    print(f"{report['n_candidates']} synthetic candidates; levels {report['levels']}")
    for c in report["candidates"][:3]:
        print(f"  {c['symbol']}: level {c['level']} ({c['level_title']}); blocked at {c['blocker']} ({c['blocker_status']})")
    return report


if __name__ == "__main__":
    main()
