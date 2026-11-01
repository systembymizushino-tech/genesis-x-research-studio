"""Example: list the declared benchmarks and check each protocol names a registered workflow.

    python modules/domain_18_model_reliability/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> list:
    from genesis_x_validation.splitters import leave_one_group_out
    from genesis_x_workflows.definitions import list_workflows
    from modules.domain_18_model_reliability.benchmarks import load_benchmarks
    from workflows import load_all

    load_all()
    registered = {w.id for w in list_workflows()}
    benchmarks = load_benchmarks()
    for b in benchmarks:
        missing = [p["workflow"] for p in b["protocols"] if p["workflow"] not in registered]
        print(f"{b['id']} ({b['status']}): baselines {', '.join(b['baselines'])}; unit {b['unit_of_analysis']}"
              + (f"; UNREGISTERED workflows: {missing}" if missing else ""))
    labels = ["young", "young", "young", "young", "old", "old", "old", "old"]
    donors = ["y1", "y1", "y2", "y2", "o1", "o1", "o2", "o2"]
    folds = list(leave_one_group_out(labels, donors))
    print(f"Donor-aware splitting: {len(folds)} folds for 4 donors; held out per fold: {[f.heldout_groups for f in folds]}")
    return benchmarks


if __name__ == "__main__":
    main()
