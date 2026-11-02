"""Example: conformal stage sets for SYNTHETIC donors, and the horizon review, in a throwaway sandbox.

    python modules/domain_25_frontier_research/examples/example_workflow.py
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
        run = box.run("frontier.conformal_agex", {"dataset_version_id": version}, {"max_features": 6})
        report = box.result(run["id"], "conformal-report.json")
        review = box.result(box.run("frontier.horizon_review", {})["id"], "horizon-review.json")
    print(report["verdict"])
    for r in report["runs"]:
        print(f"  {r['score']} alpha={r['alpha']}: coverage {r['covered']}/{r['n']}, mean set size {r['mean_set_size']:.2f}")
    for e in review["entries"]:
        print(f"  {e['id']}: {e['advance_met']}/{e['advance_total']} advance met, {e['kill_triggered']}/{e['kill_total']} kill triggered, flag {e['review_flag']}")
    return report


if __name__ == "__main__":
    main()
